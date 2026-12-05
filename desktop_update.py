"""Signed, user-approved Windows updates for BKDStock."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request

APP_KEY = "bkdstock"
APP_NAME = "BKDStock"
API_BASE = "https://app.midanic.com"
MAX_UPDATE_BYTES = 512 * 1024 * 1024
VERSION_PATTERN = re.compile(r"^\d+(?:\.\d+){1,3}$")
SHA256_PATTERN = re.compile(r"^[a-f0-9]{64}$")

TEXT = {
    "check": "Rechercher les mises à jour",
    "pilot": "Code d'accès testeur",
    "pilot_prompt": "Saisissez le code pilote fourni par Midanic. Laissez vide pour le supprimer.",
    "code_saved": "Code testeur enregistré.",
    "code_removed": "Code testeur supprimé.",
    "no_update": "Vous utilisez déjà la dernière version.",
    "check_failed": "Impossible de rechercher les mises à jour.",
    "new_version": "La version {version} est disponible.\n\n{notes}\n\nLa télécharger maintenant ?",
    "downloading": "Téléchargement et vérification de la mise à jour…",
    "download_failed": "La mise à jour n'a pas pu être téléchargée ou vérifiée.",
    "ready": "La mise à jour est vérifiée. Fermer le programme et l'installer maintenant ?",
    "not_exe": "La mise à jour est disponible uniquement depuis l'application Windows installée.",
    "key_missing": "La clé de vérification des mises à jour est absente. Contactez le support.",
    "title": "Mises à jour BKDStock",
    "download_title": "Téléchargement de la mise à jour",
    "install_failed": "Windows n'a pas pu installer la mise à jour. Le programme actuel a été conservé.",
}


class UpdateError(Exception):
    pass


def _config_path() -> str:
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(root, "BKDStock", "desktop_updates.json")


def _text(key: str, **values: str) -> str:
    return TEXT[key].format(**values)


def load_pilot_code() -> str:
    try:
        with open(_config_path(), "r", encoding="utf-8") as config:
            value = json.load(config).get("pilot_code", "")
            return value if isinstance(value, str) else ""
    except (OSError, ValueError, TypeError):
        return ""


def save_pilot_code(code: str) -> None:
    path = _config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not code:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    with open(path + ".tmp", "w", encoding="utf-8") as config:
        json.dump({"pilot_code": code}, config)
    os.replace(path + ".tmp", path)


def _public_key_path() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bundled = os.path.join(sys._MEIPASS, "desktop_update_public_key.pem")
        if os.path.isfile(bundled):
            return bundled
    base = sys.executable if getattr(sys, "frozen", False) else __file__
    return os.path.join(os.path.dirname(os.path.abspath(base)), "desktop_update_public_key.pem")


def _compare_versions(left: str, right: str) -> int:
    left_parts = [int(part) for part in left.split(".")]
    right_parts = [int(part) for part in right.split(".")]
    for index in range(max(len(left_parts), len(right_parts))):
        difference = (left_parts[index] if index < len(left_parts) else 0) - (
            right_parts[index] if index < len(right_parts) else 0
        )
        if difference:
            return 1 if difference > 0 else -1
    return 0


def _verify_manifest(manifest: dict, signature: str, current_version: str) -> None:
    if manifest.get("appKey") != APP_KEY:
        raise UpdateError("invalid application")
    version = manifest.get("version")
    if not isinstance(version, str) or not VERSION_PATTERN.fullmatch(version):
        raise UpdateError("invalid version")
    if _compare_versions(version, current_version) <= 0:
        raise UpdateError("not newer")
    if not isinstance(manifest.get("fileSize"), int) or not 1 <= manifest["fileSize"] <= MAX_UPDATE_BYTES:
        raise UpdateError("invalid file size")
    if not isinstance(manifest.get("sha256"), str) or not SHA256_PATTERN.fullmatch(manifest["sha256"]):
        raise UpdateError("invalid file hash")
    if not isinstance(manifest.get("fileName"), str) or not manifest["fileName"].lower().endswith(".exe"):
        raise UpdateError("invalid filename")
    path = manifest.get("downloadPath")
    parsed = urllib.parse.urlsplit(path if isinstance(path, str) else "")
    if parsed.scheme or parsed.netloc or not re.fullmatch(
        r"/api/storage/(?:r2-objects|objects)/[A-Za-z0-9%._~/-]+",
        parsed.path,
    ):
        raise UpdateError("invalid download path")
    key_path = _public_key_path()
    if not os.path.isfile(key_path):
        raise UpdateError("missing public key")
    with open(key_path, "rb") as key_file:
        key_data = key_file.read()
    if not key_data.startswith(b"-----BEGIN PUBLIC KEY-----"):
        raise UpdateError("missing public key")
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        public_key = serialization.load_pem_public_key(key_data)
        if not isinstance(public_key, Ed25519PublicKey):
            raise UpdateError("wrong key type")
        canonical = json.dumps(
            manifest,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        public_key.verify(base64.b64decode(signature, validate=True), canonical)
    except UpdateError:
        raise
    except Exception as error:
        raise UpdateError("signature verification failed") from error


def _check_update(current_version: str) -> dict | None:
    request = urllib.request.Request(
        f"{API_BASE}/api/desktop-updates/{APP_KEY}/check",
        data=json.dumps({
            "currentVersion": current_version,
            "pilotCode": load_pilot_code() or None,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=6) as response:
            result = json.loads(response.read(1024 * 1024).decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as error:
        raise UpdateError("update check failed") from error
    if not result.get("updateAvailable"):
        return None
    manifest = result.get("manifest")
    signature = result.get("signature")
    if not isinstance(manifest, dict) or not isinstance(signature, str):
        raise UpdateError("missing signed manifest")
    _verify_manifest(manifest, signature, current_version)
    return manifest


def _download(manifest: dict, progress_callback) -> str:
    parsed = urllib.parse.urlsplit(manifest["downloadPath"])
    url = urllib.parse.urljoin(
        API_BASE,
        parsed.path + (("?" + parsed.query) if parsed.query else ""),
    )
    target_dir = os.path.dirname(os.path.abspath(sys.executable))
    fd, staged = tempfile.mkstemp(prefix=".bkdstock-update-", suffix=".exe", dir=target_dir)
    digest = hashlib.sha256()
    downloaded = 0
    try:
        request = urllib.request.Request(url, headers={"Accept": "application/octet-stream"})
        with os.fdopen(fd, "wb") as output, urllib.request.urlopen(request, timeout=30) as response:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                downloaded += len(chunk)
                if downloaded > MAX_UPDATE_BYTES or downloaded > manifest["fileSize"]:
                    raise UpdateError("download exceeds expected size")
                digest.update(chunk)
                output.write(chunk)
                progress_callback(downloaded, manifest["fileSize"])
        if downloaded != manifest["fileSize"] or digest.hexdigest() != manifest["sha256"]:
            raise UpdateError("download hash mismatch")
        return staged
    except Exception:
        try:
            os.remove(staged)
        except OSError:
            pass
        raise


def _vb_string(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _start_installer(staged: str) -> None:
    if not getattr(sys, "frozen", False) or not sys.executable.lower().endswith(".exe"):
        raise UpdateError("not a packaged application")
    target = os.path.abspath(sys.executable)
    backup = target + f".previous.{os.getpid()}"
    helper = os.path.join(tempfile.gettempdir(), f"bkdstock_update_{os.getpid()}.vbs")
    script = "\r\n".join([
        "On Error Resume Next",
        "Dim fso, shell, target, staged, backup, workdir, attempts",
        "Set fso = CreateObject(\"Scripting.FileSystemObject\")",
        "Set shell = CreateObject(\"WScript.Shell\")",
        f"target = {_vb_string(target)}",
        f"staged = {_vb_string(staged)}",
        f"backup = {_vb_string(backup)}",
        f"workdir = {_vb_string(os.getcwd())}",
        "attempts = 0",
        "Do",
        "  Err.Clear",
        "  fso.MoveFile target, backup",
        "  If Err.Number = 0 Then Exit Do",
        "  attempts = attempts + 1",
        "  If attempts >= 120 Then Exit Do",
        "  WScript.Sleep 500",
        "Loop",
        "If Err.Number = 0 Then fso.MoveFile staged, target",
        "If Err.Number = 0 Then",
        "  fso.DeleteFile backup, True",
        "  shell.CurrentDirectory = workdir",
        "  shell.Run Chr(34) & target & Chr(34), 1, False",
        "Else",
        "  If fso.FileExists(backup) And Not fso.FileExists(target) Then fso.MoveFile backup, target",
        "  MsgBox \"Windows n'a pas pu installer la mise à jour. La version précédente a été restaurée.\", 16, \"BKDStock\"",
        "  If fso.FileExists(staged) Then fso.DeleteFile staged, True",
        "End If",
        "WScript.Sleep 1000",
        "fso.DeleteFile WScript.ScriptFullName, True",
    ])
    with open(helper, "w", encoding="utf-16") as helper_file:
        helper_file.write(script)
    subprocess.Popen(
        ["wscript.exe", helper],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def configure_pilot_code(parent) -> None:
    from tkinter import messagebox, simpledialog

    code = simpledialog.askstring(
        _text("pilot"),
        _text("pilot_prompt"),
        parent=parent,
        initialvalue=load_pilot_code(),
    )
    if code is None:
        return
    cleaned = code.strip()
    save_pilot_code(cleaned)
    messagebox.showinfo(
        _text("pilot"),
        _text("code_saved" if cleaned else "code_removed"),
        parent=parent,
    )


def check_for_updates(parent, current_version: str, manual: bool = False) -> None:
    from tkinter import messagebox, ttk
    import tkinter as tk

    def checked(manifest: dict | None, error: Exception | None) -> None:
        if not parent.winfo_exists():
            return
        if error:
            if manual:
                text = _text("key_missing") if str(error) == "missing public key" else _text("check_failed")
                messagebox.showerror(_text("title"), text, parent=parent)
            return
        if not manifest:
            if manual:
                messagebox.showinfo(_text("title"), _text("no_update"), parent=parent)
            return
        if not messagebox.askyesno(
            _text("title"),
            _text("new_version", version=manifest["version"], notes=manifest.get("releaseNotes") or ""),
            parent=parent,
        ):
            return
        if not getattr(sys, "frozen", False):
            messagebox.showerror(_text("title"), _text("not_exe"), parent=parent)
            return

        window = tk.Toplevel(parent)
        window.title(_text("download_title"))
        window.transient(parent)
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", lambda: None)
        window.grab_set()
        ttk.Label(window, text=_text("downloading"), padding=12).pack(fill="x")
        bar = ttk.Progressbar(window, mode="determinate", maximum=100)
        bar.pack(fill="x", padx=12, pady=(0, 12))
        window.update_idletasks()

        def progress(downloaded: int, total: int) -> None:
            value = min(100, int(downloaded * 100 / max(total, 1)))
            parent.after(0, lambda: bar.configure(value=value))

        def finished(staged: str | None, error: Exception | None) -> None:
            if window.winfo_exists():
                window.grab_release()
                window.destroy()
            if error or not staged:
                messagebox.showerror(_text("title"), _text("download_failed"), parent=parent)
                return
            if not messagebox.askyesno(_text("title"), _text("ready"), parent=parent):
                try:
                    os.remove(staged)
                except OSError:
                    pass
                return
            try:
                _start_installer(staged)
                parent.destroy()
            except Exception:
                try:
                    os.remove(staged)
                except OSError:
                    pass
                messagebox.showerror(_text("title"), _text("install_failed"), parent=parent)

        def download_worker() -> None:
            try:
                staged = _download(manifest, progress)
                parent.after(0, lambda: finished(staged, None))
            except Exception as error:
                parent.after(0, lambda error=error: finished(None, error))

        threading.Thread(target=download_worker, daemon=True).start()

    def worker() -> None:
        try:
            result = _check_update(current_version)
            parent.after(0, lambda: checked(result, None))
        except Exception as error:
            parent.after(0, lambda error=error: checked(None, error))

    threading.Thread(target=worker, daemon=True).start()
