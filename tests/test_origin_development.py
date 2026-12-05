"""O1 engineering acceptance, without claiming held-out qualification."""
from pathlib import Path
import tempfile
import unittest

from brainos.kernel.contracts import Refused
from demo.origin_development import OriginApplication


class OriginDevelopmentTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'origin.db'

    def open(self, **kwargs):
        app = OriginApplication(self.path, seed=17, components=3, **kwargs)
        self.addCleanup(app.close)
        return app

    def test_research_creates_next_objective_without_an_incident_or_goal_list(self):
        app = self.open()
        self.assertEqual(len(app.state['known']), 1)
        self.assertEqual(app.state['goals'], [])
        first = app.step()
        self.assertEqual(first['status'], 'researched')
        self.assertEqual(first['known'], 2)
        second = app.step()
        self.assertEqual(second['known'], 3)
        self.assertEqual(second['goal']['parent'], first['goal']['key'])
        self.assertEqual(second['goal']['pressure'], 'epistemic')
        self.assertIsNone(second['goal']['expected_gain'])
        evidence = app._receipt(second['goal']['evidence'])
        self.assertIn(second['goal']['component'], evidence['references'])
        self.assertEqual(app.summary()['cells'], 1)
        proposed = app.runtime.store.get('activity-job', second['goal']['key'] + ':proposed-skill')
        activity = app.runtime.store.get('activity-activity', proposed['activity'])
        self.assertEqual(activity['intention'], second['goal']['key'])
        # No family, rule, node role or future question supplied in observations.
        self.assertEqual(set(evidence), {'estate', 'component', 'revision', 'references'})

    def test_retained_inference_survives_restart_without_research(self):
        app = self.open()
        app.step()
        component = next(iter(app.state['known']))
        rows = app.estate.components[component].evaluation_rows()
        predictions = [app.predict(component, row) for row in rows]
        truth = [app.estate.components[component].oracle(row) for row in rows]
        self.assertEqual(predictions, truth)
        summary = app.summary()
        app.close()
        restored = self.open(resume=summary['budget_id'])
        restored.research.investigate = lambda *args: self.fail('retained inference dispatched research')
        self.assertEqual([restored.predict(component, row) for row in rows], truth)
        self.assertEqual(restored.summary()['spent'], summary['spent'])

    def test_no_research_control_cannot_acquire_or_expand(self):
        app = self.open(strategy='no-research')
        component = next(iter(app.state['known']))
        spent = app.summary()['spent']
        self.assertEqual(app.step()['status'], 'idle')
        self.assertEqual(len(app.state['known']), 1)
        self.assertIsNone(app.predict(component, [1, 2]))
        self.assertEqual(app.summary()['spent'], spent)

    def test_unobserved_component_is_not_researchable(self):
        app = self.open()
        hidden = next(c for c in app.estate.components if c not in app.state['known'])
        with self.assertRaisesRegex(Refused, 'provenance'):
            app._composition(hidden)

    def test_resume_refuses_changed_profile(self):
        app = self.open()
        budget = app.runtime.budget_id
        app.close()
        with self.assertRaisesRegex(Refused, 'profile differs'):
            self.open(resume=budget, strategy='random')
