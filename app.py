from flask import Flask, render_template, request, redirect, session
from flask_bcrypt import Bcrypt
import sqlite3
from models import init_db
from api.blog_api import api
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "SECRET123"
bcrypt = Bcrypt(app)
app.register_blueprint(api)
init_db()

# Configure upload folder
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.static_folder = 'static'
app.static_url_path = '/static'

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_image(file):
    if file and file.filename and allowed_file(file.filename):
        try:
            filename = secure_filename(file.filename)
            import time
            filename = f"{int(time.time())}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            file.save(filepath)
            
            # Return path that Flask can serve
            return f"/static/uploads/{filename}"
        except Exception as e:
            print(f"Error saving image: {e}")
            return None
    return None


# ---------- ROUTES ----------
@app.route("/")
def home():
    conn = sqlite3.connect("blog.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM posts ORDER BY id DESC")
    posts = cur.fetchall()
    conn.close()
    return render_template("home.html", posts=posts)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = bcrypt.generate_password_hash(request.form["password"]).decode('utf-8')

        conn = sqlite3.connect("blog.db")
        cur = conn.cursor()
        cur.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        conn.commit()
        conn.close()

        return redirect("/login")

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("blog.db")
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE username=?", (username,))
        user = cur.fetchone()
        conn.close()

        if user and bcrypt.check_password_hash(user[2], password):
            session["user_id"] = user[0]
            session["username"] = user[1]
            return redirect("/")
        else:
            return "Invalid credentials"

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit(id):
    conn = sqlite3.connect("blog.db")
    cur = conn.cursor()

    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]

        # Handle image upload
        image_path = None
        if 'image' in request.files:
            file = request.files['image']
            image_path = save_image(file)

        if image_path:
            cur.execute("UPDATE posts SET title=?, content=?, image_path=? WHERE id=?", (title, content, image_path, id))
        else:
            cur.execute("UPDATE posts SET title=?, content=? WHERE id=?", (title, content, id))

        conn.commit()
        conn.close()
        return redirect("/")

    cur.execute("SELECT * FROM posts WHERE id=?", (id,))
    post = cur.fetchone()
    conn.close()
    return render_template("edit.html", post=post)

@app.route("/delete/<int:id>")
def delete(id):
    conn = sqlite3.connect("blog.db")
    cur = conn.cursor()
    
    # Get post to find image path
    cur.execute("SELECT image_path FROM posts WHERE id=?", (id,))
    post = cur.fetchone()
    
    # Delete image file if it exists
    if post and post[0]:
        image_file = post[0].replace('/static/', '')
        image_path = os.path.join('static', image_file)
        if os.path.exists(image_path):
            os.remove(image_path)
    
    cur.execute("DELETE FROM posts WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/create", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]
        image_path = None

        # Handle image upload
        if 'image' in request.files:
            file = request.files['image']
            image_path = save_image(file)
            print(f"Image save result: {image_path}")  # Debug

        conn = sqlite3.connect("blog.db")
        cur = conn.cursor()
        cur.execute("""
        INSERT INTO posts (title, content, user_id, image_path)
        VALUES (?, ?, ?, ?)
        """, (title, content, session["user_id"], image_path))
        
        print(f"Inserted post with image_path: {image_path}")  # Debug
        conn.commit()
        conn.close()
        return redirect("/")

    return render_template("create.html")

@app.route("/post/<int:id>", methods=["GET", "POST"])
def view_post(id):
    conn = sqlite3.connect("blog.db")
    cur = conn.cursor()

    # Load post
    cur.execute("SELECT * FROM posts WHERE id=?", (id,))
    post = cur.fetchone()

    # Load comments
    cur.execute("SELECT c.content, u.username FROM comments c JOIN users u ON c.user_id = u.id WHERE post_id=?", (id,))
    comments = cur.fetchall()

    if request.method == "POST":
        comment_text = request.form["comment"]
        cur.execute("INSERT INTO comments (content, post_id, user_id) VALUES (?, ?, ?)",
                    (comment_text, id, session["user_id"]))
        conn.commit()
        conn.close()
        return redirect(f"/post/{id}")

    conn.close()
    return render_template("post.html", post=post, comments=comments)

@app.route("/search")
def search():
    q = request.args.get("q")

    conn = sqlite3.connect("blog.db")
    cur = conn.cursor()
    cur.execute("SELECT * FROM posts WHERE title LIKE ?", ('%' + q + '%',))
    results = cur.fetchall()
    conn.close()

    return render_template("home.html", posts=results)

if __name__ == "__main__":
    app.run(debug=True)
