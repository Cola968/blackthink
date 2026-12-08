#!/usr/bin/env python3
"""Prepare official lichess-bot config. Does not connect or start the bot."""
import argparse, os, tempfile, pathlib, shutil, sys
import yaml


def configure(config, rated, idle_minutes=10):
    if not isinstance(idle_minutes, int) or not 2 <= idle_minutes <= 60:
        raise ValueError('Idle interval must be between 2 and 60 minutes')
    if not isinstance(config, dict) or not isinstance(config.get('engine'), dict):
        raise ValueError('Not a lichess-bot configuration')
    for key in ('challenge', 'matchmaking'):
        if not isinstance(config.get(key), dict):
            raise ValueError('Missing challenge or matchmaking section')
    c, m = config['challenge'], config['matchmaking']
    c.update(concurrency=1, accept_bot=True, only_bot=False,
             variants=['standard'], time_controls=['blitz', 'rapid'],
             modes=['casual', 'rated'] if rated else ['casual'],
             min_base=180, max_base=900, min_increment=0, max_increment=15)
    if 'games_reserved_for_humans' in c:
        c['games_reserved_for_humans'] = 0
    if 'preference' in c:
        c['preference'] = 'human'
    # Keep block lists, allow lists, rating restrictions and other safety settings.
    m.update(allow_matchmaking=rated, allow_during_games=False,
             challenge_variant='standard', challenge_timeout=idle_minutes,
             challenge_initial_time=[180], challenge_increment=[2],
             challenge_mode='rated' if rated else 'casual', rating_preference='none')
    # Do not keep sending similar challenges to bots that decline.
    if rated and m.get('challenge_filter', 'none') == 'none':
        m['challenge_filter'] = 'coarse'
    # Existing overrides could generate different clocks or variants. Refuse rather than overwrite.
    if m.get('overrides') or m.get('challenge_days'):
        raise ValueError('Review matchmaking overrides/correspondence before applying')
    return config


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('config', type=pathlib.Path)
    ap.add_argument('--rated', action='store_true', help='Enable rated play after successful casual smoke game')
    ap.add_argument('--idle-minutes', type=int, default=10, choices=range(2, 61), help='Minutes idle before challenging another bot (2–60)')
    ap.add_argument('--backup-dir', type=pathlib.Path, help='Private backup directory outside the repository; required for --apply')
    ap.add_argument('--apply', action='store_true', help='Write only while the bot is stopped and no active games remain')
    a=ap.parse_args()
    try:
        p=a.config.resolve(strict=True)
        with p.open(encoding='utf-8-sig') as f:
            cfg=yaml.safe_load(f)
        configure(cfg,a.rated,a.idle_minutes)
        if not a.apply:
            print('Dry run OK. No configuration written. Mode:', 'rated+casual' if a.rated else 'casual only')
            return 0
        # The original may contain credentials. Never write backups into the repository.
        if a.backup_dir is None:
            raise ValueError('Private backup directory required')
        bd=a.backup_dir.resolve(strict=True)
        if not bd.is_dir() or any((parent/'.git').exists() for parent in (bd,*bd.parents)):
            raise ValueError('Backup directory must be outside a Git working tree')
        fd, backup=tempfile.mkstemp(prefix=p.name+'.private-backup-',dir=bd)
        os.close(fd)
        shutil.copyfile(p,backup)
        fd,tmp=tempfile.mkstemp(prefix=p.name+'.tmp-',dir=p.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:
                yaml.safe_dump(cfg,f,sort_keys=False,allow_unicode=True)
                f.flush(); os.fsync(f.fileno())
            os.replace(tmp,p)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        print('Configuration saved. Private backup created in requested directory. Bot not started.')
        return 0
    except (OSError,ValueError,yaml.YAMLError):
        # YAML parse errors may contain source lines with secrets. Never print them.
        print('Configuration rejected; review file path, schema and matchmaking restrictions locally.',file=sys.stderr)
        return 1

if __name__=='__main__':
    raise SystemExit(main())
