# Versioning

## Overview

- **Units tab** (in the front) — for **students**: view published course content.
- **Course editor** — for **teachers**: manage course units and versions.

## Features

- Start a draft version
- Publish it
- Publish an old version
- Start a draft from old versions

## Setup

1. Create a virtual environment:

   ```bash
   python -m venv .venv
   ```

2. Activate it:

   - **Windows (PowerShell or CMD):**
     ```bash
     .venv\Scripts\activate
     ```
   - **macOS / Linux:**
     ```bash
     source .venv/bin/activate
     ```

3. Install Django:

   ```bash
   pip install django
   ```

## How to run the app

1. Apply database migrations:

   ```bash
   python manage.py migrate
   ```

2. Populate the database:

   ```bash
   python manage.py populate
   ```

3. Start the development server:

   ```bash
   python manage.py runserver
   ```

Then open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in your browser.
