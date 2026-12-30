import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlmodel import SQLModel, Session, create_engine

from api import soga
from deploy import soga_push
from models.node import Node
from models.soga import SogaInstance, SogaRoute, SogaRouteOut


class CopyTest(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(engine)
        self.db = Session(engine)
        self.addCleanup(self.db.close)
        for i in (1, 2, 3):
            self.db.add(Node(id=i, name=str(i), host=str(i), kind="soga" if i < 3 else "landing"))
        for i in (1, 2):
            self.db.add(SogaInstance(id=i, node_id=i, folder_name=str(i), routes_token=str(i)))
            self.db.add(SogaRoute(id=i, instance_id=i, rules=["*"], is_fallback=True, remark=str(i)))
            self.db.add(SogaRouteOut(route_id=i, landing_node_id=3, listen=str(i)))
        self.db.commit()
        self.original = self.conf = "# test\r\nroutes_url=old\r\nid=123\r\n"
        self.enter(patch.object(soga, "_panel_public_url", return_value="https://panel.example"))
        self.enter(patch.object(soga_push, "read_conf", side_effect=lambda *_: self.conf))
        self.enter(patch.object(soga_push, "write_conf", side_effect=self.write))
        self.restart = self.enter(patch.object(soga_push, "restart_soga"))

    def enter(self, ctx):
        self.addCleanup(ctx.stop)
        return ctx.start()

    def write(self, node, folder, value):
        self.assertEqual((node.id, folder), (2, "2"))
        self.conf = value

    def copy(self, source=1, overwrite=True):
        return soga.copy_routes(2, soga.CopyRoutes(source_id=source, target_node_id=2,
                                                   overwrite=overwrite), self.db)

    def test_existing_server_listen(self):
        out = self.db.query(SogaRouteOut).filter_by(route_id=2).one()
        out.listen = "192.0.2.1:443"
        self.db.commit()
        change = soga.ListenChange(instance_ids=[2], new_ip="2001:db8::1")
        self.assertEqual(soga.batch_listen(2, change, self.db)["count"], 1)
        self.assertEqual(out.listen, "192.0.2.1:443")
        change.preview = False
        with self.assertRaises(HTTPException):
            soga.batch_listen(1, change, self.db)
        self.assertEqual(soga.batch_listen(2, change, self.db)["count"], 1)
        self.assertEqual(out.listen, "[2001:db8::1]:443")
        self.assertEqual(self.db.get(SogaInstance, 2).routes_token, "2")
        self.assertEqual(soga.get_instance_routes(1, self.db)["routes"][0]["outs"][0]["listen"], "1")
        self.assertIsNone(soga._listen_value("", None, change.new_ip, False))
        self.restart.assert_not_called()

    def test_copy(self):
        self.assertEqual(self.copy()["copied"], 1)
        token = self.db.get(SogaInstance, 2).routes_token
        self.assertNotIn(token, ["1", "2"])
        self.assertEqual(self.db.get(SogaInstance, 1).routes_token, "1")
        self.assertEqual(self.conf, self.original.replace("old", soga._build_routes_url("https://panel.example", 2, token)))
        route = soga.get_instance_routes(2, self.db)["routes"][0]
        self.assertEqual((route["remark"], route["outs"][0]["listen"]), ("1", "1"))
        self.restart.assert_called_once()

    def test_restore(self):
        self.restart.side_effect = [RuntimeError(), "ok"]
        with self.assertRaises(HTTPException) as exc:
            self.copy()
        self.assertIn("已恢复", exc.exception.detail)
        self.assertEqual(self.conf, self.original)
        self.assertEqual(self.db.get(SogaInstance, 2).routes_token, "2")
        route = soga.get_instance_routes(2, self.db)["routes"][0]
        self.assertEqual((route["remark"], route["outs"][0]["listen"]), ("2", "2"))

    def test_reject(self):
        with self.assertRaises(HTTPException):
            self.copy(overwrite=False)
        with self.assertRaises(HTTPException):
            self.copy(source=2)
        self.restart.assert_not_called()
        self.assertEqual(self.conf, self.original)
