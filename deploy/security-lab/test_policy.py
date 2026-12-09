"""No containers are created. Validate the rendered policy and fail-closed cases."""

from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch

import controller as lab


TOKEN = "0" * 32


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lab.check_context()
        lab.check_source()
        cls.config = lab.check_config(TOKEN)

    def rejected(self, update, reason):
        candidate = deepcopy(self.config)
        update(candidate)
        with patch.object(lab, "compose", return_value=json.dumps(candidate)):
            with self.assertRaisesRegex(lab.GateError, reason):
                lab.check_config(TOKEN)

    def test_wrong_context(self):
        with patch.object(lab, "run", return_value="other-context"), patch.object(lab, "docker") as docker:
            with self.assertRaisesRegex(lab.GateError, "wrong Docker context"):
                lab.check_context()
            docker.assert_not_called()

    def test_docker_endpoint_env_override(self):
        with patch.dict(os.environ, {"DOCKER_HOST": "rejected"}), patch.object(lab, "run") as run:
            with self.assertRaisesRegex(lab.GateError, "Docker environment override"):
                lab.check_context()
            run.assert_not_called()

    def test_live_volume(self):
        self.rejected(lambda c: c["volumes"]["postgres-data"].update(name="agnobet_postgres-data"), "unexpected volume")

    def test_live_secret_mount(self):
        self.rejected(lambda c: c["services"]["redis"]["volumes"][-1].update(source="C:/outside/health.password"), "unsafe bind")

    def test_connection_url(self):
        self.rejected(lambda c: c["services"]["postgres"]["environment"].update(
            PGURL="postgresql://unexpected.invalid/agnobet"), "unexpected connection URL")

    def test_public_port(self):
        self.rejected(lambda c: c["services"]["target"].update(ports=[{"host_ip": "0.0.0.0"}]), "sandbox differs")

    def test_external_network(self):
        self.rejected(lambda c: c["networks"]["traffic"].update(internal=False), "unexpected network")

    def test_resource_overflow(self):
        self.rejected(lambda c: c["services"]["target"].update(mem_limit=20 * lab.GIB), "resource limits differ")

    def test_unknown_image(self):
        self.rejected(lambda c: c["services"]["client"].update(image="unknown-image"), "unapproved image")

    def test_project_collision(self):
        candidate = {"Name": f"/{lab.PROJECT}-target-1", "Config": {"Labels": {}}}
        with patch.object(lab, "docker", return_value=f"other-id|{lab.PROJECT}-target-1|"), \
                patch.object(lab, "inspect", return_value=[candidate]):
            with self.assertRaisesRegex(lab.GateError, "ownership or name conflict"):
                lab.owned_inventory(None)

    def test_stop_rejects_unknown_service(self):
        inventory = {"container": {"unknown": {"Id": "other-id", "State": {"Running": True}}}}
        with patch.object(lab, "owned_inventory", return_value=inventory), patch.object(lab, "docker") as docker:
            with self.assertRaisesRegex(lab.GateError, "unexpected container"):
                lab.stop(TOKEN)
            docker.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
