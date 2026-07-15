"""
Ardhangini — One-command launcher.
Run this ONE file to start the website, the admin panel, and the API —
all together on http://localhost:5000

Usage:
    python run.py
"""
from app import app, create_app

if __name__ == "__main__":
    create_app()
    print("\n" + "=" * 60)
    print("  Ardhangini is running!")
    print("  Website:     http://localhost:5000")
    print("  Admin Panel: http://localhost:5000/admin")
    print("  Login:       admin@ardhangini.in / admin123")
    print("=" * 60 + "\n")
    app.run(debug=True, port=5000, host="0.0.0.0")
