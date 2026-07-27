# Config Loader

Implement `load_config(files: list[str]) -> dict` in `loader.py` that loads and
merges configuration from YAML and JSON files. Later files override earlier ones.

Handle the following environments for overrides (load config-{env}.json if it exists):
- `ENVIRONMENT` env var selects the active environment (default: "development")
- After loading base files, load `config-{env}.json` as an override

Note: YAML support is optional for this benchmark, but the function should accept
.yaml files and either parse them or raise a clear error.
