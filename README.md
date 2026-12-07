# Jira Worklog Extractor

## Overview
Jira Worklog Extractor is a FastAPI web application that retrieves and displays the time logged in Jira within a specified date range. It finds issues where the current user logged work, extracts that user's worklogs, and displays them in a browser-based dashboard for tracking utilization.

## Features
- Fetches Jira issues within the given date range (max 45 days apart).
- Extracts and filters worklogs for the current user.
- Calculates and displays logged time in hours, with a per-day breakdown.
- Filter results by ticket number (full key or number only) directly in the dashboard, with a live sum of matching logged hours.
- Displays a summary of total logged hours and utilization against an 8h/day target.
- Summary | Chart toggle: a per-day bar chart of logged hours (green ≥ 8h, amber < 8h, with an 8h target line); click a bar to jump to that day's entries.
- Log time directly to a Jira ticket from the dashboard (`Log Time` dialog with Ticket ID, start date/time, Jira/decimal duration parsing, and optional work description).

## Prerequisites
Before running the app, ensure you have:
- Python installed (see `.python-version` / `pyproject.toml` for the required version).
- [uv](https://docs.astral.sh/uv/) installed (`pip install uv` or see the official docs).
- Access to Jira API with the necessary permissions.

## Installation
1. Install dependencies using `uv`:
   ```sh
   uv sync
   ```
   This will automatically create a virtual environment and install all dependencies from `pyproject.toml` (or `uv.lock` if present).

2. To add a new dependency:
   ```sh
   uv add <package-name>
   ```

3. Run the API server within the managed environment:
   ```sh
   uv run python -m app.main
   ```
   Then open `static/index.html` in a browser, or serve it, and connect it to the running API to use the dashboard.

## Docker Build and Push
To build the Docker image for this application and push it to Docker Hub, follow these steps:

1. **Build the Docker image**:
   Use the following command to build the image with a tag. Replace `docker_hub/jira-worklog:1.0` with your desired Docker Hub username and image tag.

   ```sh
   docker build . -t docker_hub/jira-worklog:tag
   ```

2. **Push the image to Docker Hub**:
   After building, push the image to your Docker Hub repository. Ensure you are logged in to your Docker Hub account via the command line.

   ```sh
   docker push docker_hub/jira-worklog:tag
   ```

## Error Handling
- If a sync fails (bad credentials, invalid date range, Jira unreachable), the dashboard shows the error with a **Try Again** button.
- Ensure API credentials and network access to Jira are properly configured.

## License
This project is licensed under the MIT License.

## Contributions
Feel free to open issues or submit pull requests to improve the project.