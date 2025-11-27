from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from flask_login import UserMixin, LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import random

app = Flask(__name__)
app.config['SECRET_KEY'] = 'hackathon-secret-key-change-this' 
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///events.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Association Table
rsvps = db.Table('rsvps',
    db.Column('user_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('event_id', db.Integer, db.ForeignKey('event.id'), primary_key=True)
)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    faculty = db.Column(db.String(50)) 
    residence = db.Column(db.String(50))
    year_level = db.Column(db.String(20))
    social_points = db.Column(db.Integer, default=0)
    attending = db.relationship('Event', secondary=rsvps, lazy='subquery',
        backref=db.backref('attendees', lazy=True))
    
    def get_rank(self):
        if self.social_points >= 150: return "Campus Legend 🏆"
        if self.social_points >= 100: return "Socialite ⭐"
        if self.social_points >= 50: return "Rising Star 🚀"
        return "Newcomer 🌱"
        
    def get_next_rank_progress(self):
        if self.social_points >= 150: 
            return 100 # Max rank achieved
        if self.social_points >= 100: 
            return int((self.social_points - 100) / 50 * 100) # Progress to Legend
        if self.social_points >= 50: 
            return int((self.social_points - 50) / 50 * 100) # Progress to Socialite
        return int(self.social_points / 50 * 100) # Progress to Rising Star
        
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    date_time = db.Column(db.DateTime, nullable=False)
    organizer = db.Column(db.String(100), nullable=False, default="UBC Group")
    category = db.Column(db.String(50))
    target_faculty = db.Column(db.String(50), default="All") 
    target_residence = db.Column(db.String(50), default="All")
    image_file = db.Column(db.String(50), nullable=False, default='default.jpg')
    rsvp_count = db.Column(db.Integer, default=0)

class ForumPost(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    author = db.relationship('User', backref=db.backref('posts', lazy=True))
    category = db.Column(db.String(50)) 

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- ROUTES ---

@app.route('/')
def home():
    # 1. CATEGORY FILTER
    category_filter = request.args.get('category')
    date_filter = request.args.get('date_filter')
    
    query = Event.query
    if category_filter and category_filter != 'All':
        query = query.filter_by(category=category_filter)
    
    events = query.order_by(Event.date_time).all()

    suggested_users = [
        {'username': 'hannah2006', 'faculty': 'Arts', 'initial': 'H'},
        {'username': 'mike_runs', 'faculty': 'Kinesiology', 'initial': 'M'},
        {'username': 'jen_w99', 'faculty': 'Science', 'initial': 'J'},
        {'username': 'david_05', 'faculty': 'Engineering', 'initial': 'D'}
    ]

    mutuals_per_event = {} 
    for event in events:
        random.seed(event.id) 
        mutuals_per_event[event.id] = random.randint(4, 18)

    return render_template('home_pro.html', events=events, suggested_users=suggested_users, mutuals_per_event=mutuals_per_event, current_filter=category_filter)

@app.route("/event/<int:event_id>")
def event_detail(event_id):
    event = Event.query.get_or_404(event_id)
    map_link = f"https://www.google.com/maps/search/?api=1&query={event.location}"
    
    # --- DEMO: Fake Attendees & HISTORY ---
    past_events_pool = [
        "Bike Kitchen (Oct 14)", "Wreck Beach BBQ (Sept 10)", 
        "Storm the Wall (Mar 20)", "Block Party (Apr 15)",
        "Imagine Day (Sept 02)", "UBC Hacks (Jan 20)"
    ]

    fake_pool = [
        {'username': 'sarah_j', 'faculty': 'Arts'}, {'username': 'mike_runs', 'faculty': 'Kinesiology'},
        {'username': 'jen_w99', 'faculty': 'Science'}, {'username': 'alex_c', 'faculty': 'Commerce'},
        {'username': 'sam_p', 'faculty': 'Arts'}, {'username': 'chris_codes', 'faculty': 'Science'},
        {'username': 'jess_music', 'faculty': 'Music'}, {'username': 'tom_e', 'faculty': 'Engineering'},
        {'username': 'lily_n', 'faculty': 'Nursing'}, {'username': 'ben_l', 'faculty': 'Law'},
        {'username': 'emma_d', 'faculty': 'LFS'}, {'username': 'noah_b', 'faculty': 'Sauder'},
        {'username': 'hannah2006', 'faculty': 'Arts'}
    ]
    
    random.seed(event.id)
    demo_attendees = random.sample(fake_pool, k=random.randint(8, 14))
    
    # Assign random shared history (Some have 1, some have 3, some have 0)
    for attendee in demo_attendees:
        chance = random.random()
        if chance > 0.2: # 80% chance they have history
            # Randomly assign 1 to 3 past events
            attendee['history'] = random.sample(past_events_pool, k=random.randint(1, 3))
        else:
            attendee['history'] = []

    display_count = len(event.attendees) + len(demo_attendees) + random.randint(2, 5)

    return render_template('event_detail.html', title=event.title, event=event, map_link=map_link, demo_attendees=demo_attendees, display_count=display_count)

@app.route('/setup')
def setup():
    db.drop_all()
    db.create_all()
    
    u1 = User(username="Arts_Student", email="arts@ubc.ca", faculty="Arts", residence="Commuter", year_level="3", social_points=110)
    u1.set_password("password")
    db.session.add(u1)
    
    u2 = User(username="Kin_Star", email="kin@ubc.ca", faculty="Kinesiology", residence="Place Vanier", year_level="1", social_points=40)
    u2.set_password("password")
    db.session.add(u2)
    
    events_list = [
        {
            "title": "AUS x EUS H(AUS) Party 🍻", "loc": "Arts Student Centre", "date": datetime(2025, 11, 29, 21, 0),
            "org": "AUS x EUS", "cat": "Social", "img": "haus_party.jpeg",
            "desc": """GET EXCITEDDDD because we are throwing our FIRST-EVER H(AUS) party together on SATURDAY, Nov 29! 📣📣\n\nCome join A(US) at the Arts Student Centre for a night of drinks, music, and good company! 🌟🍻👯‍♀️\n\n🎟️ Tickets: $5 Early Bird | $8 General\n*One free drink included with the ticket!\n⚠️ Disclaimer: This event is 19+ only."""
        },
        {
            "title": "OktoberfEUSt 🥨", "loc": "The ESC", "date": datetime(2025, 10, 17, 19, 0),
            "org": "EUS", "cat": "Social", "img": "oktoberfeust.jpeg",
            "desc": """OktoberfEUSt is back this Friday - and it’s going to be our wildest one yet!\n\nEnjoy $2 beers, a sizzling BBQ 🌭, fresh pretzels 🥨, and a live band 🎸 to keep the energy high all night long! Best part? It’s FREE ENTRY!"""
        },
        {
            "title": "E-Retreat 2025 🏕️", "loc": "Gambier Island", "date": datetime(2025, 9, 12, 10, 0),
            "org": "Engineering Society", "cat": "First Year", "img": "eretreat.jpeg",
            "desc": """E-Retreat is right around the corner for you incoming first years! ☀️🌊🛶\n\nGet ready to spend an awesome weekend on Gambier Island 🏝️ with 100 of your new best friends as you brave the outdoors and learn about what it takes to be an engineer!"""
        },
        {
            "title": "Intro to the Outdoors 🌊", "loc": "Tower Beach", "date": datetime(2025, 10, 7, 17, 30),
            "org": "VOC x Surf Club", "cat": "Wellness", "img": "outdoors.jpeg",
            "desc": """Looking to get involved in some outdoor activities but don’t know where to start…? Make your way down to our INTRO TO THE OUTDOORS event!\n\nWe will be working with @ubcvoc to show and tell all our surfing/ camping knowledge. We’ll end the night with a bonfire + s’mores and hotdogs."""
        },
        {
            "title": "Welcome Back BBQ 🌭", "loc": "Wreck Beach", "date": datetime(2025, 9, 10, 17, 30),
            "org": "VOC", "cat": "Social", "img": "bbq.jpeg",
            "desc": """A new school year has begun, and we are super stoked to start the year off by making new friends, seeing new faces, and socializing while the weather is still good! ☀️\n\nSo, let’s celebrate and enjoy with a beautiful beach barbecue-potluck-bonanza!"""
        },
        {
            "title": "MTA Seminar w/ Muay Thai Academy 🥊", "loc": "301 W Broadway", "date": datetime(2025, 11, 9, 12, 30),
            "org": "UBC Muay Thai", "cat": "Wellness", "img": "muaythai.jpeg",
            "desc": """GET READY FOR A ONCE IN A LIFETIME EXPERIENCE‼️ UBC Muay Thai is partnering with Muay Thai Academy to bring you a unique experience - a seminar with Coach Adrian and Petch!\n\nGet a taste of training in a REAL GYM and getting taught by PRO FIGHTERS 🥊"""
        },
        {
            "title": "Shakespeare in Love 🎭", "loc": "Performance Works", "date": datetime(2025, 11, 13, 19, 0),
            "org": "UBC Players Club", "cat": "Arts", "img": "shakespeare.jpeg",
            "desc": """Shakespeare in Love opens in just under 2 weeks!\n\nWelcome to the what if world of passionate young poet and player William Shakespeare. Lee Hall’s stage adaptation of the Academy Award®-winning 1998 film."""
        },
        {
            "title": "👻 Enter if you dare: PVRA Haunted House", "loc": "Vanier Ballroom", "date": datetime(2025, 10, 30, 19, 0),
            "org": "PVRA", "cat": "Social", "img": "haunted.jpeg",
            "desc": "PVRA Haunted House is back this year and it’s even spookier! 😳\n\nDate: Thursday 30th October\nTime: 7:00 - 9:00 pm."
        }
    ]

    for e in events_list:
        new_event = Event(
            title=e["title"], location=e["loc"], date_time=e["date"], organizer=e["org"],
            description=e["desc"], category=e["cat"], image_file=e["img"], 
            target_faculty="All", target_residence="All", rsvp_count=0
        )
        db.session.add(new_event)
        
    db.session.commit()
    return "<h1>✅ Database Reset with 8 Full Events!</h1><p><a href='/'>Go Home</a></p>"

# --- LOGIN & RSVP ROUTES ---
@app.route('/rsvp/<int:event_id>')
@login_required
def rsvp(event_id):
    event = Event.query.get_or_404(event_id)
    if event not in current_user.attending:
        current_user.attending.append(event)
        event.rsvp_count += 1
        current_user.social_points += 10
        db.session.commit()
        flash(f"RSVP Confirmed! +10 Social Points! 🌟")
    return redirect(url_for('event_detail', event_id=event_id))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated: return redirect(url_for('home'))
    if request.method == 'POST':
        if User.query.filter_by(email=request.form['email']).first(): return redirect(url_for('register'))
        new_user = User(username=request.form['username'], email=request.form['email'], faculty=request.form['faculty'], residence=request.form['residence'], year_level=request.form['year'])
        new_user.set_password(request.form['password'])
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for('home'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated: return redirect(url_for('home'))
    if request.method == 'POST':
        user = User.query.filter_by(email=request.form['email']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('home'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route('/ra-dashboard', methods=['GET', 'POST'])
@login_required 
def dashboard(): return render_template('dashboard.html')

@app.route('/clubs')
def clubs(): return render_template('clubs.html', clubs=[])

@app.route('/profile')
@login_required
def profile(): return render_template('profile.html', user=current_user)

@app.route('/forum')
def forum():
    posts = ForumPost.query.order_by(ForumPost.timestamp.desc()).all()
    return render_template('forum.html', posts=posts)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    app.run(debug=True)
