import json
import os
from pathlib import Path


def load_config(files: list[str]) -> dict:
    """Load and merge configuration from JSON and YAML files.
    
    Args:
        files: List of file paths to load configuration from
        
    Returns:
        Merged configuration dictionary with later files overriding earlier ones
    """
    config = {}
    
    # Track files that were explicitly provided (for environment override logic)
    files_set = set()
    
    for file_path in files:
        try:
            path = Path(file_path)
            ext = path.suffix.lower()
            
            if ext == '.json':
                data = json.loads(path.read_text())
                config.update(data)
                files_set.add(path.name)
            elif ext in ('.yaml', '.yml'):
                # Import yaml only when needed for optional support
                try:
                    import yaml
                    data = yaml.safe_load(path.read_text())
                    if data:
                        config.update(data)
                    files_set.add(path.name)
                except ImportError:
                    raise RuntimeError(
                        f"YAML file '{file_path}' requires PyYAML. "
                        "Install it with: pip install pyyaml"
                    )
            else:
                # Unknown file type, skip
                continue
        except (FileNotFoundError, json.JSONDecodeError):
            # Skip non-existent files or invalid JSON
            continue
        except Exception:
            # For any other errors (like YAML parsing issues), skip
            continue
    
    # Get environment name (default to development)
    env = os.environ.get("ENVIRONMENT", "development")
    
    # Check if config-{env}.json was already in the provided files
    env_override_filename = f"config-{env}.json"
    if env_override_filename not in files_set:
        # Look for config-{env}.json in the same directories as provided files
        # and load it if found
        for file_path in files:
            try:
                path = Path(file_path)
                env_path = path.parent / env_override_filename
                if env_path.exists():
                    data = json.loads(env_path.read_text())
                    config.update(data)
                    break
            except (FileNotFoundError, json.JSONDecodeError):
                continue
    
    return config
