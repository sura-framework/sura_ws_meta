"""table.py <suite>: mean of the runs and p value (Welch) against the first configuration."""
import glob, json, os, sys
import numpy as np
from scipy import stats
def get(r, path):
    for k in path.split("."):
        if isinstance(r, list): r = r[int(k)] if len(r) > int(k) else None
        elif r is None or k not in r: return np.nan
        else: r = r[k]
    return np.nan if r is None else r
def load(suite):
    d = {}
    for f in sorted(glob.glob(os.path.expanduser(f"~/res/sys/{suite}/*/result.json"))):
        d.setdefault(f.split("/")[-2].rsplit("_r", 1)[0], []).append(json.load(open(f)))
    return d
if __name__ == "__main__":
    d = load(sys.argv[1]); base = sys.argv[3] if len(sys.argv) > 3 else None
    for m in sys.argv[2].split(","):
        print("--", m)
        for n, runs in d.items():
            v = np.array([get(r, m) for r in runs], float); v = v[~np.isnan(v)]; line = f"  {n:28} {np.mean(v) if len(v) else np.nan:9.3f} ± {np.std(v, ddof=1) if len(v) > 1 else 0:8.3f}  n={len(v)}"
            if base and n != base:
                b = np.array([get(r, m) for r in d[base]], float); line += f"  {100 * (np.mean(v) / np.nanmean(b) - 1):+7.1f} %  p={stats.ttest_ind(v, b[~np.isnan(b)], equal_var=False).pvalue:.4f}" if len(v) > 1 else ""
            print(line)
