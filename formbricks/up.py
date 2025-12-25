import subprocess
import os
from pathlib import Path

def up():
    print("Starting Formbricks...")
    
    # Get the project root (parent of formbricks directory)
    project_root = Path(__file__).resolve().parents[1]
    docker_dir = project_root / "docker"
    
    if not docker_dir.exists():
        raise FileNotFoundError(f"Docker directory not found: {docker_dir}")
    
    if not (docker_dir / "docker-compose.yml").exists():
        raise FileNotFoundError(f"docker-compose.yml not found in {docker_dir}")

    subprocess.run(
        ["docker", "compose", "up", "-d"],
        cwd=str(docker_dir),
        check=True
    )

    print("Formbricks started at http://localhost:3000")
    print("Note: Make sure to set required environment variables in docker/docker-compose.yml")
