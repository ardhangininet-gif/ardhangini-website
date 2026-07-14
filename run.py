"""
Ardhangini — One-command launcher.
Run this ONE file to start the website, the admin panel, and the API —
all together on http://localhost:5000

Usage:
    python run.py
"""
import os
from app import app, create_app

if __name__ == "__main__":
    create_app()
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    print("\n" + "=" * 60)
    print("  Ardhangini is running!")
    print(f"  Website:     http://localhost:{port}")
    print(f"  Admin Panel: http://localhost:{port}/admin")
    print("  Login:       admin@ardhangini.in / admin123")
    print("=" * 60 + "\n")
    app.run(debug=debug_mode, port=port, host="0.0.0.0")
