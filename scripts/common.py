"""Shared project configuration for all scripts.

Every project folder E (the "extraction folder") holds:
  E/project.json             sources, templates, cross-checks (see references/project_config.md)
  E/schema/schema_<T>.csv    one column schema per template
  E/inventory/page_inventory.csv   one row per page: source, page, template, date (filled in phase 0)
"""
import os, sys, json, csv, datetime as dt

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def load(E):
    p = os.path.join(E, 'project.json')
    if not os.path.exists(p):
        raise SystemExit(f'missing {p} - copy examples/<example>/project.json and edit it (see references/project_config.md)')
    cfg = json.load(open(p, encoding='utf-8-sig'))
    cfg.setdefault('rows_per_sheet', 24)
    cfg.setdefault('day_start_hour', 7)
    cfg.setdefault('no_operation_dates', [])
    cfg.setdefault('shared_tags', [])
    cfg.setdefault('rotate_pages', {})
    for name, t in cfg['templates'].items():
        t.setdefault('table_size', [4400, 2600])
        t.setdefault('header_px', 520)
        t.setdefault('data_col_to_grid_col', {})
        t.setdefault('time_labels', [])
        t.setdefault('status', None)
        if not t.get('column_bounds'):
            t['column_bounds'] = None          # not calibrated yet (calibrate_columns.py)
    return cfg


def template_names(cfg):
    return list(cfg['templates'])


def tpl(cfg, name):
    if name not in cfg['templates']:
        raise SystemExit(f'unknown template {name}; project.json has {list(cfg["templates"])}')
    return cfg['templates'][name]


def source_name(cfg, pid):
    return cfg['sources'][pid]['file']


def source_id_by_name(cfg):
    return {v['file']: k for k, v in cfg['sources'].items()}


def rotation(cfg, pid, page):
    """Rotation (0/90/180/270, clockwise) to make a rendered page upright: per-page override, else per-source."""
    return int(cfg['rotate_pages'].get(f'{pid}:{page}', cfg['sources'][pid].get('rotate', 0)))


def schema(E, name):
    p = os.path.join(E, 'schema', f'schema_{name}.csv')
    if not os.path.exists(p):
        raise SystemExit(f'missing schema file {p}')
    return list(csv.DictReader(open(p, encoding='utf-8-sig')))


def inventory(E):
    p = os.path.join(E, 'inventory', 'page_inventory.csv')
    if not os.path.exists(p):
        return []
    return list(csv.DictReader(open(p, encoding='utf-8-sig')))


def timestamps(cfg, report_date):
    """True date-time of each printed row: row 1 = report_date at day_start_hour, one row per hour."""
    d = dt.date.fromisoformat(report_date) if isinstance(report_date, str) else report_date
    t0 = dt.datetime(d.year, d.month, d.day, cfg['day_start_hour'])
    return [t0 + dt.timedelta(hours=i) for i in range(cfg['rows_per_sheet'])]


def write_csv(path, header, rows):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def key(pid, page):
    return f'{pid}_p{int(page):03d}'
