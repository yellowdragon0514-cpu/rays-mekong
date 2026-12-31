#!/usr/bin/env python3
"""
Rays Mekong research — 3-Month (90-Day) Backup & Archive Manager.

Rules:
  1. Evergreen research articles (articles/YYYY/MM/DD/) are NEVER deleted from the live site
     to protect Google Search Console rankings and AdSense revenue.
  2. Time-sensitive Issue News items in data/news.json older than 90 days (3 months)
     are backed up to backups/YYYY/MM/DD/news_archived.json and removed from the live feed.
  3. Whenever archiving runs (or --force-snapshot is passed), a compressed snapshot
     backups/YYYY/MM/DD/site_backup.tar.gz is saved locally (gitignored).
  4. Local backup archives older than --keep-backup-days (default 365) are pruned automatically.
"""
import argparse, datetime, json, os, shutil, tarfile

REPO = "/Users/ray/rays-mekong"
BACKUP_ROOT = os.path.join(REPO, "backups")
NEWS_PATH = os.path.join(REPO, "data", "news.json")
ARTICLES_PATH = os.path.join(REPO, "data", "articles.json")


def parse_ymd(s):
    try:
        return datetime.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def make_snapshot(today, dry_run=False):
    dest_dir = os.path.join(BACKUP_ROOT, today.strftime("%Y"), today.strftime("%m"), today.strftime("%d"))
    tar_path = os.path.join(dest_dir, "site_backup.tar.gz")
    if dry_run:
        print(f"[DRY-RUN] Would create snapshot: {tar_path}")
        return dest_dir
    os.makedirs(dest_dir, exist_ok=True)
    with tarfile.open(tar_path, "w:gz") as tar:
        for rel in ["data", "sitemap.xml", "robots.txt", "index.html"]:
            full = os.path.join(REPO, rel)
            if os.path.exists(full):
                tar.add(full, arcname=rel)
    print(f"[BACKUP] Saved snapshot: {tar_path} ({os.path.getsize(tar_path):,} bytes)")
    return dest_dir


def archive_old_news(today, news_days=90, dry_run=False):
    if not os.path.exists(NEWS_PATH):
        return 0
    items = json.load(open(NEWS_PATH, encoding="utf-8"))
    cutoff = today - datetime.timedelta(days=news_days)
    keep, archived = [], []
    for item in items:
        d = parse_ymd(item.get("date"))
        if d and d < cutoff:
            archived.append(item)
        else:
            keep.append(item)
    if not archived:
        print(f"[OK] No Issue News older than {news_days} days (cutoff {cutoff}). Live news: {len(keep)}.")
        return 0

    dest_dir = make_snapshot(today, dry_run=dry_run)
    arch_file = os.path.join(dest_dir, "news_archived.json")
    if dry_run:
        print(f"[DRY-RUN] Would archive {len(archived)} news items -> {arch_file}, keeping {len(keep)} live.")
        return len(archived)

    existing_arch = []
    if os.path.exists(arch_file):
        existing_arch = json.load(open(arch_file, encoding="utf-8"))
    seen = {x["id"] for x in existing_arch}
    merged_arch = existing_arch + [x for x in archived if x["id"] not in seen]
    with open(arch_file, "w", encoding="utf-8") as f:
        json.dump(merged_arch, f, ensure_ascii=False, indent=2)
    with open(NEWS_PATH, "w", encoding="utf-8") as f:
        json.dump(keep, f, ensure_ascii=False, indent=2)
    print(f"[ARCHIVED] Moved {len(archived)} news items (> {news_days}d) -> {arch_file}. Live news: {len(keep)}.")
    return len(archived)


def prune_old_backups(today, keep_days=365, dry_run=False):
    if not os.path.exists(BACKUP_ROOT):
        return 0
    cutoff = today - datetime.timedelta(days=keep_days)
    removed = 0
    for y in sorted(os.listdir(BACKUP_ROOT)):
        yp = os.path.join(BACKUP_ROOT, y)
        if not os.path.isdir(yp) or not y.isdigit():
            continue
        for m in sorted(os.listdir(yp)):
            mp = os.path.join(yp, m)
            if not os.path.isdir(mp) or not m.isdigit():
                continue
            for d in sorted(os.listdir(mp)):
                dp = os.path.join(mp, d)
                if not os.path.isdir(dp) or not d.isdigit():
                    continue
                try:
                    dt = datetime.date(int(y), int(m), int(d))
                except ValueError:
                    continue
                if dt < cutoff:
                    if dry_run:
                        print(f"[DRY-RUN] Would prune old backup dir: {dp}")
                    else:
                        shutil.rmtree(dp)
                        print(f"[PRUNED] Removed old backup dir: {dp}")
                    removed += 1
    return removed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--news-days", type=int, default=90, help="Archive Issue News older than N days (default 90 = 3 months)")
    parser.add_argument("--keep-backup-days", type=int, default=365, help="Prune local backup folders older than N days (default 365)")
    parser.add_argument("--force-snapshot", action="store_true", help="Always save today's snapshot even if no news is archived")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    today = datetime.date.today()
    archived = archive_old_news(today, news_days=args.news_days, dry_run=args.dry_run)
    if args.force_snapshot and archived == 0:
        make_snapshot(today, dry_run=args.dry_run)
    prune_old_backups(today, keep_days=args.keep_backup_days, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
