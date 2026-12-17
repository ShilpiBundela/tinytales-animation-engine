import tempfile
import unittest
from pathlib import Path
from orchestration import Node, Executor, WorkflowFailed, plan

class WorkflowTests(unittest.TestCase):
    def test_invalid_graph(self):
        for nodes in ([Node("a","x",("b",))],[Node("a","x",("a",))],[Node("a","x"),Node("a","x")]):
            with self.assertRaises(ValueError):
                plan(nodes)

    def test_retry_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"jobs.db"
            calls = []
            def first(p,deps,key):
                calls.append(("first",key))
                return p["value"]
            def second(p,deps,key):
                calls.append(("second",key))
                if len(calls)==2:
                    raise RuntimeError("transient")
                return deps["a"]+1
            nodes = [Node("b","second",("a",)),Node("a","first")]
            actions = {"first":first,"second":second}
            self.assertEqual(Executor(path,actions).run("job",nodes,{"value":2}),{"a":2,"b":3})
            self.assertEqual(calls[1],calls[2])
            self.assertEqual(Executor(path,actions).run("job",nodes,{"value":2}),{"a":2,"b":3})
            self.assertEqual(len(calls),3)
            with self.assertRaises(ValueError):
                Executor(path,actions).run("job",nodes,{"value":4})

    def test_failure_blocks_dependents(self):
        with tempfile.TemporaryDirectory() as d:
            calls=[]
            def fail(p,deps,key):
                calls.append(key)
                raise RuntimeError()
            def blocked(*args):
                self.fail("dependent executed")
            e=Executor(Path(d)/"jobs.db",{"fail":fail,"blocked":blocked})
            nodes=[Node("a","fail",attempts=2),Node("b","blocked",("a",))]
            for _ in range(2):
                with self.assertRaises(WorkflowFailed):
                    e.run("job",nodes,{})
            self.assertEqual(len(calls),2)
            self.assertEqual(calls[0],calls[1])

    def test_crash_reuses_key(self):
        with tempfile.TemporaryDirectory() as d:
            keys=[]
            def action(p,deps,key):
                keys.append(key)
                if len(keys)==1:
                    raise KeyboardInterrupt()
                return 7
            path=Path(d)/"jobs.db"
            with self.assertRaises(KeyboardInterrupt):
                Executor(path,{"x":action}).run("job",[Node("a","x")],{})
            self.assertEqual(Executor(path,{"x":action}).run("job",[Node("a","x")],{}),{"a":7})
            self.assertEqual(keys[0],keys[1])
