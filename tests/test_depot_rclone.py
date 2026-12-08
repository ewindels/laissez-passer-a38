import json
import unittest

from lpa38 import depot


class BilanRcloneTest(unittest.TestCase):
    def test_garde_les_dernieres_statistiques(self):
        """Sans terminal, `--progress` n'écrit rien : le bilan vient du journal JSON de rclone."""
        lignes = [
            json.dumps({"level": "notice", "msg": "Config file \"x\" not found - using defaults"}),
            json.dumps({"level": "error", "msg": "a.html: échec"}),
            json.dumps({"level": "notice", "msg": "...", "stats": {"transfers": 1, "deletes": 0, "checks": 5, "elapsedTime": 30.2}}),
            json.dumps({"level": "notice", "msg": "...", "stats": {"transfers": 3, "deletes": 2, "checks": 9, "errors": 1, "elapsedTime": 61.7}}),
        ]
        messages, stats = depot.bilan_rclone(lignes)
        self.assertEqual(stats["transfers"], 3)
        self.assertEqual(messages[0], "  error : a.html: échec")
        self.assertEqual(messages[-1].strip(), "3 envoyés, 2 supprimés, 9 vérifiés, 1 erreurs, 62 s")
        self.assertEqual(len(messages), 3)  # l'avis de configuration absente est tu


if __name__ == "__main__":
    unittest.main()
