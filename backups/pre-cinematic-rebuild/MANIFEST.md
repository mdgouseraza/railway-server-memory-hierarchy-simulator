# Backup Manifest — Pre-Cinematic-Rebuild
- Git commit: 3077b6b7e3ce0ba3e6ef4d4eec8c2be3016677c5
- Git branch: backup/pre-cinematic-rebuild
- Git tag: backup-pre-cinematic
- Date: 2026-12-09T22:22:59Z

## Recovery
```bash
git checkout backup/pre-cinematic-rebuild   # or: git reset --hard 3077b6b7e3ce0ba3e6ef4d4eec8c2be3016677c5
```
This directory is a file-level snapshot of web/, backend/, api/,
pyproject.toml, vercel.json, README.md, docs/, assets/ASSET_LICENSES.md.
Binary assets (web/models/*.glb, textures) are identical to commit 3077b6b7e3ce0ba3e6ef4d4eec8c2be3016677c5 —
restore via git if this snapshot is ever incomplete.
