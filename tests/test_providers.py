import unittest
import tempfile
from pathlib import Path
from providers import Router, Budget, MockProvider, Response, ProviderError
from orchestration import Executor, Node

class Stub:
    def __init__(self, cost=3, fail=False):
        self.cost, self.fail, self.calls = cost, fail, []
    def quote(self, request):
        return self.cost
    def generate(self, request, *, timeout, key):
        self.calls.append((timeout,key))
        if self.fail:
            raise TimeoutError()
        return Response({"ok":True},self.cost)

class ProviderTests(unittest.TestCase):
    def test_fallback_and_reservation(self):
        a,b=Stub(3,True),Stub(2)
        budget=Budget(5)
        router=Router({"a":a,"b":b},budget)
        self.assertEqual(router.generate({"kind":"text"},["a","b"],key="job"),{"ok":True})
        self.assertEqual(budget.used,5)
        self.assertEqual(a.calls[0][1],"job:a")
        self.assertGreater(b.calls[0][0],0)
        self.assertLessEqual(b.calls[0][0],10)
    def test_budget_prevents_calls(self):
        a=Stub(3)
        router=Router({"a":a,"mock":MockProvider()},Budget(0))
        self.assertTrue(router.generate({"kind":"image"},["a","mock"],key="x")["mock"])
        self.assertEqual(a.calls,[])
    def test_all_fail(self):
        router=Router({"a":Stub(1,True)},Budget(1))
        with self.assertRaises(ProviderError):
            router.generate({"kind":"text"},["a"],key="x")
    def test_mock_workflow_resume(self):
        with tempfile.TemporaryDirectory() as d:
            router=Router({"mock":MockProvider()},Budget(0))
            action=router.action(["mock"])
            e=Executor(Path(d)/"jobs.db",{"ai":action})
            nodes=[Node("generate","ai")]
            first=e.run("job",nodes,{"kind":"text"})
            self.assertEqual(first,e.run("job",nodes,{"kind":"text"}))
            self.assertEqual(len(router.events),1)
            self.assertEqual(router.budget.used,0)
    def test_invalid_timeout(self):
        router=Router({"mock":MockProvider()},Budget(0))
        with self.assertRaises(ValueError):
            router.generate({"kind":"text"},["mock"],key="x",timeout=float("nan"))
