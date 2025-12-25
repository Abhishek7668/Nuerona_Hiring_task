import subprocess
import os
from pathlib import Path

def down():
    print("Stopping Formbricks...")
    
    # Get the project root (parent of formbricks directory)
    project_root = Path(__file__).resolve().parents[1]
    docker_dir = project_root / "docker"
    
    if not docker_dir.exists():
        raise FileNotFoundError(f"Docker directory not found: {docker_dir}")

    subprocess.run(
        ["docker", "compose", "down"],
        cwd=str(docker_dir),
        check=True
    )

    print("Formbricks stopped successfully.")
