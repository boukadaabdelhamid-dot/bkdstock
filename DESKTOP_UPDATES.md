# Mises à jour BKDStock

## Préparer la première version avec mise à jour

1. Le dépôt Platform doit fournir la paire de clés Ed25519. Le fichier privé reste exclusivement dans le gestionnaire de secrets du service API et ne doit jamais être ajouté à GitHub.
2. Copier la clé publique correspondante dans `desktop_update_public_key.pem`.
3. Sous Windows, lancer `BUILD_EXE.bat`. Le fichier produit est `dist\BKDStock.exe`.
4. Installer cette première version manuellement. Les versions ultérieures remplacent uniquement l'EXE et conservent `bkdstock.db` ainsi que le dossier de lancement.

La version initiale avec le mécanisme de mise à jour est `1.0.0`. Utilisez ensuite une version numérique supérieure.

## Utilisation

BKDStock vérifie les mises à jour au démarrage sans bloquer le programme. L'utilisateur peut aussi lancer **Rechercher les mises à jour** sur l'écran de connexion. Chaque mise à jour nécessite son accord avant téléchargement, puis une confirmation avant la fermeture et l'installation.

Les testeurs saisissent leur code temporaire via **Code d'accès testeur**. Il est conservé séparément de la base de données, dans `%APPDATA%\BKDStock\desktop_updates.json`.

L'application vérifie la signature Ed25519, l'identifiant de l'application, la version, le chemin de stockage autorisé, la taille et l'empreinte SHA-256 avant de proposer l'installation. Si la clé publique n'est pas configurée, les mises à jour restent désactivées et le logiciel continue de fonctionner.

La signature des mises à jour ne constitue pas une signature Authenticode. Sans certificat Windows, SmartScreen peut signaler un éditeur inconnu.
