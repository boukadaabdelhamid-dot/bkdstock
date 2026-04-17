# Workspace

## Overview

This workspace contains a pnpm monorepo plus a standalone Python/tkinter BKDSTOCK correction file.

## Current standalone deliverable

- `bkdstock_corrige.py` is the corrected BKDSTOCK desktop application copied from the attached original source.
- The original uploaded source remains in `attached_assets/Pasted--BKDSTOCK-Application-de-Gest-1776442351642_1776442351647.txt`.

## BKDSTOCK changes

- Added charges, inventory, store settings, TVA option, and fiche history tables.
- Added menu pages for Charges, Inventaire, and Paramètres.
- Disabled dashboard access for non-admin roles.
- Added purchase-cost hiding for non-admin users in product and stock lists.
- Added caisse balance display and price masking in the sales screen.
- Added TVA handling on sales and invoice/ticket output.
- Enhanced invoice/ticket output with store contact settings and formatted numbers without comma thousands separators.
- Added top products and top clients by profit in reports.

## Validation

- `bkdstock_corrige.py` was checked with Python syntax compilation using a temporary Python environment.
- Module import was also checked using a Tk-enabled Python environment.
