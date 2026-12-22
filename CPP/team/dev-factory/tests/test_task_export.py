"""The task export records activity only: no evaluation fields, no secrets, nothing invented."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web"))
import task_export  # noqa: E402

BANNED = ("score", "rating", "rank", "benchmark", "strength", "weakness", "recommend", "grade", "performance")
T0 = 1_797_400_000_000


def ev(sec, tool, agent="backend-engineer", **kw):
    from datetime import datetime, timezone
    return dict({"at": datetime.fromtimestamp(T0 / 1000 + sec, tz=timezone.utc).isoformat(timespec="seconds"), "tool": tool, "agent_type": agent}, **kw)


class TaskExport(unittest.TestCase):
    def build(self, events, msgs):
        return task_export.build("backend-engineer", "Khoa", events, msgs, {"lead": "Minh Duc", "backend-engineer": "Khoa"})

    def test_tasks_split_at_boss_messages(self):
        msgs = [{"t": T0, "from": "user", "text": "Fix the API"}, {"t": T0 + 60000, "from": "user", "text": "Now the docs"},
                {"t": T0 + 30000, "from": "member", "who": "backend-engineer", "text": "BLOCKED: no access to the database, token=abcd1234efgh5678"}]
        d = self.build([ev(10, "Read", target="api.py"), ev(20, "Edit", target="api.py"), ev(70, "Write", target="README.md"), ev(80, "SendMessage", peer="lead")], msgs)
        self.assertEqual(d["export_info"]["total_tasks"], 2)
        t1, t2 = d["tasks"]
        self.assertEqual(t1["original_request"], "Fix the API")
        self.assertEqual([f["name"] for f in t1["files"]["read"]], ["api.py"])
        self.assertEqual([f["name"] for f in t1["files"]["modified"]], ["api.py"])
        self.assertEqual(t1["errors"][0]["label"], "BLOCKED")
        self.assertNotIn("abcd1234efgh5678", json.dumps(d))
        self.assertEqual([f["name"] for f in t2["files"]["written"]], ["README.md"])
        self.assertEqual(t2["communications"][0]["with"], "lead")
        self.assertIsNone(t2["communications"][0]["content"])     # the text of a direct message is not logged: never invented
        self.assertEqual(t1["time"]["duration_seconds"], 30)

    def test_small_talk_is_not_a_task(self):
        msgs = [{"t": T0, "from": "user", "text": "Hi, how are you?"}, {"t": T0 + 1000, "from": "member", "who": "backend-engineer", "text": "Fine, thanks!"},
                {"t": T0 + 60000, "from": "user", "text": "Fix the API"}]
        d = self.build([ev(2, "mcp__chat__say"), ev(3, "SendMessage", peer="lead"), ev(70, "Read", target="api.py"), ev(75, "mcp__chat__say")], msgs)
        self.assertEqual([x["original_request"] for x in d["tasks"]], ["Fix the API"])

    def test_a_start_mark_is_not_a_step(self):
        d = self.build([ev(5, "Read", target="a.py", phase="start", tool_use_id="x"), ev(6, "Read", target="a.py", tool_use_id="x")], [{"t": T0, "from": "user", "text": "Go"}])
        self.assertEqual(len(d["tasks"][0]["execution_process"]), 1)

    def test_other_agents_are_left_out(self):
        d = self.build([ev(5, "Read", agent="research-agent", target="x.md")], [{"t": T0, "from": "user", "text": "Go"}])
        self.assertEqual(d["tasks"], [])

    def test_no_evaluation_fields(self):
        d = self.build([ev(5, "Read", target="a.py")], [{"t": T0, "from": "user", "text": "Review it"}])
        keys = []
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    keys.append(k.lower()); walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk({k: v for k, v in d.items() if k != "export_info"} | {"export_info": {k: v for k, v in d["export_info"].items() if k != "data_notes"}})
        for k in keys:
            self.assertFalse(any(b in k for b in BANNED), k)

    def test_activity_without_a_request_is_not_a_task(self):
        d = self.build([ev(5, "Read", target="a.py")], [])
        self.assertEqual(d["tasks"], [])
        d = self.build([ev(5, "Read", target="a.py"), ev(70, "Read", target="b.py")], [{"t": T0 + 60000, "from": "user", "text": "Go"}])
        self.assertEqual([x["original_request"] for x in d["tasks"]], ["Go"])      # the work before the first request is left out


class TaskMemory(unittest.TestCase):
    """One file, every task kept 30 days after its last activity, then deleted."""
    NAMES = {"backend-engineer": "Khoa"}

    def now(self, days=0):
        return datetime.fromtimestamp(T0 / 1000, tz=timezone.utc) + timedelta(days=days, seconds=100)

    def test_saved_and_expired_after_30_days(self):
        with tempfile.TemporaryDirectory() as d:
            msgs = [{"t": T0, "from": "user", "text": "Fix the API"}]
            st = task_export.sync(Path(d), self.NAMES, [ev(10, "Read", target="api.py")], msgs, self.now())
            self.assertEqual(len(st["agents"]["backend-engineer"]["tasks"]), 1)
            self.assertTrue((Path(d) / "task-memory.json").is_file())
            # the logs are gone (chat reset, log cut): the task stays in the memory
            task_export.sync(Path(d), self.NAMES, [], [], self.now(29))
            self.assertEqual(len(task_export.load_store(Path(d))["agents"]["backend-engineer"]["tasks"]), 1)
            doc = task_export.from_store(task_export.load_store(Path(d)), "backend-engineer", "Khoa", self.now(29))
            self.assertEqual(doc["export_info"]["total_tasks"], 1)
            self.assertIn("kept_until", doc["tasks"][0])
            # 31 days after its last activity it is deleted from the file itself
            task_export.sync(Path(d), self.NAMES, [], [], self.now(31))
            self.assertEqual(task_export.load_store(Path(d))["agents"]["backend-engineer"]["tasks"], {})
            self.assertNotIn("Fix the API", (Path(d) / "task-memory.json").read_text(encoding="utf-8"))

    def test_a_shorter_copy_never_replaces_a_fuller_one(self):
        with tempfile.TemporaryDirectory() as d:
            msgs = [{"t": T0, "from": "user", "text": "Go"}]
            task_export.sync(Path(d), self.NAMES, [ev(10, "Read", target="a.py"), ev(20, "Edit", target="a.py")], msgs, self.now())
            task_export.sync(Path(d), self.NAMES, [ev(10, "Read", target="a.py")], msgs, self.now())
            (t,) = task_export.load_store(Path(d))["agents"]["backend-engineer"]["tasks"].values()
            self.assertEqual(len(t["execution_process"]), 2)

    def test_only_the_ticked_tasks_are_exported(self):
        with tempfile.TemporaryDirectory() as d:
            msgs = [{"t": T0, "from": "user", "text": "One"}, {"t": T0 + 60000, "from": "user", "text": "Two"}]
            st = task_export.sync(Path(d), self.NAMES, [ev(10, "Read", target="a.py"), ev(70, "Read", target="b.py")], msgs, self.now())
            doc = task_export.from_store(st, "backend-engineer", "Khoa", self.now())
            self.assertEqual(doc["export_info"]["total_tasks"], 2)
            ids = [x["task_id"] for x in doc["tasks"]]
            one = task_export.only(task_export.from_store(st, "backend-engineer", "Khoa", self.now()), {ids[1]})
            self.assertEqual([x["original_request"] for x in one["tasks"]], ["Two"])
            self.assertEqual(one["export_info"]["total_tasks"], 1)

    def test_talk_only_tasks_already_stored_are_removed(self):
        with tempfile.TemporaryDirectory() as d:
            store = {"agents": {"backend-engineer": {"agent_name": "Khoa", "tasks": {"task_1": {"task_id": "task_1", "time": {"completed_at": self.now().isoformat()},
                     "execution_process": [{"type": "action", "tool": "mcp__chat__say"}], "communications": []}}}}}
            (Path(d) / "task-memory.json").write_text(json.dumps(store), encoding="utf-8")
            st = task_export.sync(Path(d), self.NAMES, [], [], self.now())
            self.assertEqual(st["agents"]["backend-engineer"]["tasks"], {})

    def test_team_task_collects_mcp_handoffs_and_shared_files(self):
        names = {"lead": "Minh", "backend-engineer": "Khoa", "frontend-engineer": "Linh"}
        msgs = [{"t": T0, "from": "user", "text": "Build it"}, {"t": T0 + 30000, "from": "member", "who": "frontend-engineer", "to": "backend-engineer", "text": "API ready?"}]
        events = [ev(5, "Agent", agent="", peer="frontend-engineer"), ev(10, "mcp__blender__export", agent="frontend-engineer"), ev(12, "mcp__chat__say", agent="frontend-engineer"),
                  ev(15, "Read", agent="frontend-engineer", target="a.glb"), ev(40, "Read", agent="backend-engineer", target="a.glb"), ev(45, "SendMessage", agent="backend-engineer", peer="frontend-engineer")]
        with tempfile.TemporaryDirectory() as d:
            st = task_export.sync(Path(d), names, events, msgs, self.now())
        grants = [{"agent": "frontend-engineer", "server": "blender", "status": "connected", "by": "user", "t": int(T0 / 1000)}]
        (tt,) = task_export.team_tasks(st, names, [{"t": T0 + 3000, "event": "model", "agent": "frontend-engineer", "tier": "sonnet"}], [], grants)
        self.assertEqual([s["server"] for s in tt["mcp"]["servers_used"]], ["blender"])      # the chat tool is not an outside MCP server
        self.assertEqual(tt["mcp"]["servers_used"][0]["calls"], 1)
        self.assertEqual([h["to"] for h in tt["coordination"]["handoffs"]], ["frontend-engineer", "frontend-engineer"])
        self.assertEqual(tt["coordination"]["messages"][0]["content"], "API ready?")
        self.assertEqual(tt["coordination"]["dispatch_records"][0]["tier"], "sonnet")
        self.assertEqual(tt["shared_resources"]["files_touched_by_several_agents"][0]["name"], "a.glb")
        self.assertEqual([a["agent_id"] for a in tt["participants"]], ["lead", "frontend-engineer", "backend-engineer"])
        self.assertEqual(len(tt["agent_tasks"]), 3)
        flat = json.dumps(tt).lower()
        for banned in ("score", "rating", "ranking", "benchmark", "strength", "weakness", "recommend"):
            self.assertNotIn(banned, flat)

    def test_stored_tasks_without_a_request_are_removed(self):
        with tempfile.TemporaryDirectory() as d:
            tk = {"task_id": "task_1", "original_request": None, "time": {"completed_at": self.now().isoformat()}, "execution_process": [{"type": "action", "tool": "Read"}], "communications": []}
            (Path(d) / "task-memory.json").write_text(json.dumps({"agents": {"backend-engineer": {"agent_name": "Khoa", "tasks": {"task_1": tk}}}}), encoding="utf-8")
            st = task_export.sync(Path(d), self.NAMES, [], [], self.now())
            self.assertEqual(st["agents"]["backend-engineer"]["tasks"], {})

    def test_old_log_lines_do_not_come_back(self):
        with tempfile.TemporaryDirectory() as d:
            msgs = [{"t": T0, "from": "user", "text": "Old"}]
            st = task_export.sync(Path(d), self.NAMES, [ev(10, "Read", target="a.py")], msgs, self.now(45))
            self.assertEqual(st["agents"]["backend-engineer"]["tasks"], {})


if __name__ == "__main__":
    unittest.main()
