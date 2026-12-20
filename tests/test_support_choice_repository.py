import unittest
from types import SimpleNamespace

from repositories.service_request_repository import (
    ServiceRequestRepositoryError,
    decide_service_request_support,
)


class FakeRpcCall:
    def __init__(self, result=None, error=None):
        self.result = result or {}
        self.error = error

    def execute(self):
        if self.error:
            raise self.error
        return SimpleNamespace(data=[self.result])


class FakeRpcClient:
    def __init__(self, result=None, error=None):
        self.result = result or {}
        self.error = error
        self.rpc_name = None
        self.rpc_args = None

    def rpc(self, name, args):
        self.rpc_name = name
        self.rpc_args = args
        return FakeRpcCall(self.result, self.error)


class SupportChoiceRepositoryTests(unittest.TestCase):
    def test_confirms_sending_to_support(self):
        client = FakeRpcClient({"id": "request-1", "status": "encaminhar"})

        result = decide_service_request_support(client, "request-1", True)

        self.assertEqual(result["status"], "encaminhar")
        self.assertEqual(client.rpc_name, "decide_service_request_support")
        self.assertEqual(
            client.rpc_args,
            {"p_request_id": "request-1", "p_send_to_support": True},
        )

    def test_confirms_not_sending_to_support(self):
        client = FakeRpcClient({"id": "request-2", "status": "nao_encaminhado"})

        result = decide_service_request_support(client, "request-2", False)

        self.assertEqual(result["status"], "nao_encaminhado")
        self.assertFalse(client.rpc_args["p_send_to_support"])

    def test_rejects_invalid_client_or_request_id(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            decide_service_request_support(None, "request-1", True)
        with self.assertRaises(ServiceRequestRepositoryError):
            decide_service_request_support(FakeRpcClient(), "", True)

    def test_rejects_non_boolean_decision(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            decide_service_request_support(FakeRpcClient(), "request-1", "yes")

    def test_wraps_database_error(self):
        client = FakeRpcClient(error=RuntimeError("private database detail"))

        with self.assertRaises(ServiceRequestRepositoryError) as context:
            decide_service_request_support(client, "request-1", True)

        self.assertNotIn("private database detail", str(context.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
