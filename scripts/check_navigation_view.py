"""Test navigation and camera transfer offscreen using the published native objects."""
from check_studio_ui import run

if __name__ == "__main__":
    run("check_navigation_view.cpp", camera_only=True)
