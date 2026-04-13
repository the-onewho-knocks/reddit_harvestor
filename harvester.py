#this harvests post and comments both at the same time
import requests
import csv
import time
from datetime import datetime

# --- CONFIGURATION ---
SUBREDDIT = "Teenindia"
current_before = int(time.time())
POSTS_FILE = f"r_{SUBREDDIT}_posts.csv"
COMMENTS_FILE = f"r_{SUBREDDIT}_comments.csv"

# ─────────────────────────────────────────────
# API HELPERS
# ─────────────────────────────────────────────

def fetch_submissions(before):
    """Fetch a batch of submissions (posts) before a given timestamp."""
    url = "https://api.pullpush.io/reddit/search/submission/"
    params = {'subreddit': SUBREDDIT, 'size': 100, 'before': before}
    try:
        response = requests.get(url, params=params, timeout=15)
        if response.status_code == 200:
            return response.json().get('data', [])
        print(f"[Posts] Error {response.status_code}: {response.text}")
    except Exception as e:
        print(f"[Posts] Connection failed: {e}")
    return []


def fetch_comments_for_post(post_id):
    url = "https://api.pullpush.io/reddit/search/comment/"
    all_comments = []
    before = int(time.time())

    while True:
        params = {
            'link_id': post_id,   # ← bare ID, no "t3_" prefix
            'size': 100,
            'before': before
        }
        try:
            response = requests.get(url, params=params, timeout=15)
            if response.status_code != 200:
                print(f"  [Comments] Error {response.status_code}: {response.text} for post {post_id}")
                break

            batch = response.json().get('data', [])
            if not batch:
                break

            all_comments.extend(batch)
            before = batch[-1]['created_utc']

            if len(batch) < 100:
                break

            time.sleep(0.5)

        except Exception as e:
            print(f"  [Comments] Connection failed for post {post_id}: {e}")
            break

    return all_comments


# ─────────────────────────────────────────────
# CSV WRITERS
# ─────────────────────────────────────────────

def save_posts_to_csv(posts, is_first_run):
    mode = 'w' if is_first_run else 'a'
    with open(POSTS_FILE, mode, newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if is_first_run:
            writer.writerow(['ID', 'Created_UTC', 'Author', 'Title',
                             'Selftext', 'URL', 'Score', 'Num_Comments'])
        for p in posts:
            writer.writerow([
                p.get('id'),
                datetime.fromtimestamp(p.get('created_utc', 0)),
                p.get('author'),
                p.get('title', '').replace('\n', ' '),
                p.get('selftext', '').replace('\n', ' '),
                p.get('url'),
                p.get('score'),
                p.get('num_comments')
            ])


def save_comments_to_csv(comments, post_id, is_first_run):
    mode = 'w' if is_first_run else 'a'
    with open(COMMENTS_FILE, mode, newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if is_first_run:
            writer.writerow(['Comment_ID', 'Post_ID', 'Parent_ID', 'Created_UTC',
                             'Author', 'Body', 'Score'])
        for c in comments:
            writer.writerow([
                c.get('id'),
                post_id,                                        # FK → posts CSV
                c.get('parent_id'),                             # t1_xxx = reply to comment, t3_xxx = top-level
                datetime.fromtimestamp(c.get('created_utc', 0)),
                c.get('author'),
                c.get('body', '').replace('\n', ' '),
                c.get('score')
            ])


# ─────────────────────────────────────────────
# MAIN LOOP
# ─────────────────────────────────────────────

print(f"Starting full harvest for r/{SUBREDDIT} (posts + comments)...")
first_post_write = True
first_comment_write = True
total_posts = 0
total_comments = 0

while True:
    # ── 1. Fetch a batch of posts ──
    batch = fetch_submissions(current_before)
    if not batch:
        print("No more posts found. Harvest complete.")
        break

    save_posts_to_csv(batch, first_post_write)
    first_post_write = False
    total_posts += len(batch)

    # ── 2. For each post, fetch its comments ──
    for post in batch:
        post_id = post.get('id')
        num_expected = post.get('num_comments', 0)

        if num_expected == 0:
            continue  # skip posts with no comments

        print(f"  → Fetching comments for post {post_id} (~{num_expected} expected)...")
        comments = fetch_comments_for_post(post_id)

        if comments:
            save_comments_to_csv(comments, post_id, first_comment_write)
            first_comment_write = False
            total_comments += len(comments)
            print(f"    ✓ Saved {len(comments)} comments")

        time.sleep(1)  # polite delay between posts

    # ── 3. Walk backwards in time ──
    current_before = batch[-1]['created_utc']
    readable_date = datetime.fromtimestamp(current_before).strftime('%Y-%m-%d')
    print(f"[Progress] {total_posts} posts | {total_comments} comments | up to {readable_date}")

    time.sleep(1.5)  # delay between post batches

print(f"\nDone!")
print(f"  Posts   → {POSTS_FILE} ({total_posts} rows)")
print(f"  Comments → {COMMENTS_FILE} ({total_comments} rows)")