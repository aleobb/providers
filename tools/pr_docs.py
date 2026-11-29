#!/usr/bin/env python3
"""Comprueba la declaración de impacto documental de cada PR."""
import json
import os
import re
import subprocess
import sys


def es_doc(path):
    return path.startswith("docs/") and path.endswith(".md") or path in {"README.md", "AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md"}


def comprobar(body, paths):
    section = re.search(r"^## Impacto documental\s*\n(.*?)(?=^## |\Z)", body or "", re.M | re.S)
    if not section:
        return "Falta la sección ## Impacto documental del PR."
    lines = section.group(1)
    docs = re.findall(r"^- Documentos: (.+)$", lines, re.M)
    no = re.findall(r"^- Sin impacto: (.+)$", lines, re.M)
    changed = {p for p in paths if es_doc(p)}
    if len(docs) + len(no) != 1:
        return "Declarar exactamente una opción: Documentos o Sin impacto."
    if docs:
        declared = {p.strip().strip("`") for p in docs[0].split(",")}
        if not declared or not all(es_doc(p) for p in declared) or declared != changed:
            return "Documentos debe enumerar exactamente los documentos afectados y modificados (separados por comas)."
    elif changed:
        return "Se modificó documentación: declarar Documentos en lugar de Sin impacto."
    elif len(no[0].strip()) < 15 or no[0].strip().startswith("<"):
        return "Justificar por qué no cambia documentación (mínimo 15 caracteres)."
    return None


def main():
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        pr = json.load(f)["pull_request"]
    paths = subprocess.check_output(
        ["git", "diff", "--name-only", "-z", f"{pr['base']['sha']}...{pr['head']['sha']}"],
        text=True).split("\0")
    error = comprobar(pr.get("body"), paths)
    if error:
        print(error)
        return 1
    print("Impacto documental declarado y comprobado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
