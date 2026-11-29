import os
import json

TOTAL_LEVELS = 8


class SaveManager:
    def __init__(self, base_dir):
        self.path = os.path.join(base_dir, "save_data.json")
        self.data = self._default_data()
        self.load()

    def _default_data(self):
        return {
            "version": 2,
            "levels": {
                str(i): {"completed": False, "stars": 0, "best_score": 0, "best_gems": 0}
                for i in range(1, TOTAL_LEVELS + 1)
            },
            "muted": False,
        }

    def load(self):
        if not os.path.exists(self.path):
            self.data = self._default_data()
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if not isinstance(raw, dict):
                raise ValueError("Invalid save root")
            merged = self._default_data()
            raw_levels = raw.get("levels", {})
            if isinstance(raw_levels, dict):
                for i in range(1, TOTAL_LEVELS + 1):
                    k = str(i)
                    if k in raw_levels and isinstance(raw_levels[k], dict):
                        entry = raw_levels[k]
                        merged["levels"][k] = {
                            "completed": bool(entry.get("completed", False)),
                            "stars": max(0, min(3, int(entry.get("stars", 0)))),
                            "best_score": max(0, int(entry.get("best_score", 0))),
                            "best_gems": max(0, min(3, int(entry.get("best_gems", 0)))),
                        }
            merged["muted"] = bool(raw.get("muted", False))
            self.data = merged
        except Exception:
            self.data = self._default_data()

    def save(self):
        try:
            tmp_path = self.path + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, self.path)
        except Exception:
            pass

    def record_victory(self, level_num, stars, score, gems):
        k = str(max(1, min(TOTAL_LEVELS, int(level_num))))
        entry = self.data["levels"].setdefault(
            k, {"completed": False, "stars": 0, "best_score": 0, "best_gems": 0}
        )
        is_new_record = score > entry["best_score"] or stars > entry["stars"]
        entry["completed"] = True
        entry["stars"] = max(entry["stars"], max(1, min(3, int(stars))))
        entry["best_score"] = max(entry["best_score"], max(0, int(score)))
        entry["best_gems"] = max(entry["best_gems"], max(0, min(3, int(gems))))
        self.save()
        return is_new_record

    def get_level_stats(self, level_num):
        k = str(max(1, min(TOTAL_LEVELS, int(level_num))))
        return self.data["levels"].get(
            k, {"completed": False, "stars": 0, "best_score": 0, "best_gems": 0}
        )

    def get_total_stars(self):
        return sum(self.get_level_stats(i)["stars"] for i in range(1, TOTAL_LEVELS + 1))

    def get_max_stars(self):
        return TOTAL_LEVELS * 3

    def get_completed_count(self):
        return sum(1 for i in range(1, TOTAL_LEVELS + 1) if self.get_level_stats(i)["completed"])

    def set_muted(self, muted):
        self.data["muted"] = bool(muted)
        self.save()

    def is_muted(self):
        return bool(self.data.get("muted", False))
