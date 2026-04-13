
import requests
import csv
import time
from datetime import datetime

# --- CONFIGURATION ---
SUBREDDIT = "developersIndia"
# The API will return results 'before' this timestamp. 
# We update this dynamically to walk backwards in time.
current_before = int(time.time()) 
FILE_NAME = f"r_{SUBREDDIT}_full_archive.csv"

def fetch_data(before):
    """Hits the PullPush API for submissions."""
    url = f"https://api.pullpush.io/reddit/search/submission/"
    params = {
        'subreddit': SUBREDDIT,
        'size': 100,
        'before': before
    }
    try:
        response = requests.get(url, params=params, timeout=15)
        if response.status_code == 200:
            return response.json()['data']
        else:
            print(f"Error {response.status_code}: {response.text}")
            return []
    except Exception as e:
        print(f"Connection failed: {e}")
        return []

def save_to_csv(posts, is_first_run):
    """Writes the batch to a CSV file."""
    mode = 'w' if is_first_run else 'a'
    with open(FILE_NAME, mode, newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        if is_first_run:
            writer.writerow(['ID', 'Created_UTC', 'Author', 'Title', 'Selftext', 'URL', 'Score', 'Num_Comments'])
        
        for p in posts:
            # Clean up text to prevent CSV breakage (newlines to spaces)
            body = p.get('selftext', '').replace('\n', ' ')
            title = p.get('title', '').replace('\n', ' ')
            
            writer.writerow([
                p.get('id'),
                datetime.fromtimestamp(p.get('created_utc')),
                p.get('author'),
                title,
                body,
                p.get('url'),
                p.get('score'),
                p.get('num_comments')
            ])

# --- MAIN LOOP ---
print(f"Starting harvest for r/{SUBREDDIT}...")
first_run = True
total_scraped = 0

while True:
    batch = fetch_data(current_before)
    
    if not batch:
        print("No more data found or API limit reached.")
        break
    
    save_to_csv(batch, first_run)
    
    # Update state
    first_run = False
    total_scraped += len(batch)
    
    # Set the 'before' timestamp to the oldest post in the current batch
    current_before = batch[-1]['created_utc']
    
    readable_date = datetime.fromtimestamp(current_before).strftime('%Y-%m-%d')
    print(f"Scraped {total_scraped} posts... current date: {readable_date}")
    
    # Respect the API; don't hammer it
    time.sleep(1.5)

print(f"Done. Data saved to {FILE_NAME}")     