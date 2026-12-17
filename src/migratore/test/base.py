#!/usr/bin/python
# -*- coding: utf-8 -*-

import legacy
import unittest

import migratore

from .mocks import FakeTable

try:
    import unittest.mock as mock
except ImportError:
    mock = None


class BaseTest(unittest.TestCase):
    def tearDown(self):
        unittest.TestCase.tearDown(self)
        db = migratore.Migratore.get_test(strict=False)
        db.clear()

    def test_buffer(self):
        db = migratore.Database()
        buffer = db._buffer()
        buffer.write("select * from dummy")
        result = buffer.join()
        self.assertEqual(result, "select * from dummy")
        self.assertEqual(type(result), legacy.UNICODE)

    def test_create(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="text")
        table.add_column("password", type="text")

        self.assertEqual(db.exists_table("users"), True)
        self.assertEqual(db.exists_table("users_extra"), False)
        self.assertEqual(table.has_column("username"), True)
        self.assertEqual(table.has_column("password"), True)
        self.assertEqual(table.type_column("username"), "longtext")
        self.assertEqual(table.type_column("password"), "longtext")

    def test_drop_table(self):
        db = migratore.Migratore.get_test()
        db.create_table("users")
        db.create_table("groups")
        db.drop_table("users")

        self.assertEqual(db.exists_table("users"), False)
        self.assertEqual(db.exists_table("groups"), True)

        with self.assertRaises(Exception):
            db.drop_table("users")

    def test_get_table(self):
        db = migratore.Migratore.get_test()
        db.create_table("users")
        table = db.get_table("users")

        self.assertEqual(table.name, "users")
        self.assertEqual(table.identifier, "object_id")
        self.assertEqual(table.has_column("object_id"), True)

        with self.assertRaises(RuntimeError):
            db.get_table("groups")

    def test_create_relation(self):
        db = migratore.Migratore.get_test()
        db.create_table("users")
        db.create_table("groups")
        table = db.create_relation("users_groups", "users", "groups")

        self.assertEqual(db.exists_table("users_groups"), True)
        self.assertEqual(sorted(db.names_table("users_groups")), ["groups", "users"])
        self.assertEqual(table.identifier, None)
        self.assertEqual(table.type_column("users"), "int")
        self.assertEqual(table.type_column("groups"), "int")
        self.assertEqual(table.has_index("users"), True)
        self.assertEqual(table.has_index("groups"), True)
        self.assertEqual(table.has_index("users", type="btree"), False)

        table.insert(users=1, groups=1)
        table.insert(users=1, groups=2)

        self.assertEqual(table.count(), 2)
        self.assertEqual(
            table.select(fnames="groups", users=1, order_by=(("groups", "asc"),)),
            (1, 2),
        )

        with self.assertRaises(Exception):
            table.insert(users=1, groups=1)

        self.assertEqual(table.count(), 2)

        with self.assertRaises(Exception):
            db.create_relation("users_groups", "users", "groups")

    def test_drop_relation(self):
        db = migratore.Migratore.get_test()
        db.create_table("users")
        db.create_table("groups")
        table = db.create_relation("users_groups", "users", "groups")

        self.assertEqual(db.exists_table("users_groups"), True)
        self.assertEqual(table.has_index("users"), True)
        self.assertEqual(table.has_index("groups"), True)

        db.drop_relation("users_groups")

        self.assertEqual(db.exists_table("users_groups"), False)
        self.assertEqual(db.exists_table("users"), True)
        self.assertEqual(db.exists_table("groups"), True)

        with self.assertRaises(Exception):
            db.drop_relation("users_groups")

        table = db.create_relation("users_groups", "users", "groups")

        self.assertEqual(db.exists_table("users_groups"), True)
        self.assertEqual(table.has_index("users"), True)

    def test_insert(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.add_column("description", type="text")
        table.insert(username="joamag", description='It\'s a "quoted" back\\slash')
        table.insert(username="other")
        table.insert(object_id=10, username="third")
        table.insert(username="fourth")

        result = table.select(
            fnames=("object_id", "username", "description"),
            order_by=(("object_id", "asc"),),
        )
        self.assertEqual(len(result), 4)
        self.assertEqual(result[0]["object_id"], 1)
        self.assertEqual(result[0]["description"], 'It\'s a "quoted" back\\slash')
        self.assertEqual(result[1]["object_id"], 2)
        self.assertEqual(result[1]["description"], None)
        self.assertEqual(result[2]["object_id"], 10)
        self.assertEqual(result[3]["object_id"], 11)

        with self.assertRaises(Exception):
            table.insert(object_id=10, username="duplicate")

    def test_select(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.add_column("email", type="string")
        table.insert(username="a", email="a@hive.pt")
        table.insert(username="b")
        table.insert(username="c", email="c@hive.pt")

        result = table.select(fnames="username", order_by=(("username", "asc"),))
        self.assertEqual(result, ("a", "b", "c"))

        result = table.select(fnames=("username", "email"), username="a")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], dict(username="a", email="a@hive.pt"))

        result = table.select(fnames="username", email=None)
        self.assertEqual(result, ("b",))

        result = table.select(
            fnames="username",
            where="email is not null",
            order_by=(("username", "desc"),),
        )
        self.assertEqual(result, ("c", "a"))

        result = table.select(
            fnames="username", range=(1, 2), order_by=(("username", "desc"),)
        )
        self.assertEqual(result, ("b", "a"))

        result = table.select(fnames="username", username="d")
        self.assertEqual(result, ())

        result = table.select()
        self.assertEqual(len(result), 3)
        self.assertEqual(sorted(result[0].keys()), ["email", "object_id", "username"])

    def test_update(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.add_column("email", type="string")
        table.insert(username="a", email="a@hive.pt")
        table.insert(username="b", email="b@hive.pt")
        table.update(dict(email='It\'s "new" \\'), username="a")

        self.assertEqual(table.get(fnames="email", username="a"), 'It\'s "new" \\')
        self.assertEqual(table.get(fnames="email", username="b"), "b@hive.pt")

        table.update(dict(email=None), where="username = 'b'")

        self.assertEqual(table.count(email=None), 1)
        self.assertEqual(table.get(fnames="username", email=None), "b")

        table.update(dict(username="c"))

        self.assertEqual(table.count(username="c"), 2)

    def test_delete(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.insert(username="a")
        table.insert(username="b")
        table.insert(username="c")
        table.delete(username="a")

        self.assertEqual(
            table.select(fnames="username", order_by=(("username", "asc"),)),
            ("b", "c"),
        )

        table.delete(where="username = 'c'")

        self.assertEqual(table.select(fnames="username"), ("b",))

        table.delete(username="d")

        self.assertEqual(table.count(), 1)

    def test_count(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.add_column("email", type="string")

        self.assertEqual(table.count(), 0)

        table.insert(username="a", email="a@hive.pt")
        table.insert(username="b")
        table.insert(username="c", email="c@hive.pt")

        self.assertEqual(table.count(), 3)
        self.assertEqual(table.count(username="a"), 1)
        self.assertEqual(table.count(email=None), 1)
        self.assertEqual(table.count(where="email is not null"), 2)
        self.assertEqual(table.count(username="d"), 0)

    def test_drop(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.drop()

        self.assertEqual(db.exists_table("users"), False)

        with self.assertRaises(Exception):
            table.drop()

    def test_get(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.insert(username="a")
        table.insert(username="b")

        result = table.get(fnames=("object_id", "username"), username="b")
        self.assertEqual(result, dict(object_id=2, username="b"))

        result = table.get(fnames="username", username="d")
        self.assertEqual(result, None)

    def test_first(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")

        self.assertEqual(table.first(fnames="username"), None)

        table.insert(object_id=5, username="a")
        table.insert(object_id=2, username="b")
        table.insert(object_id=9, username="c")

        self.assertEqual(table.first(fnames="username"), "b")
        self.assertEqual(table.first(fnames="username", where="object_id > 2"), "a")
        self.assertEqual(table.first(fnames="username", username="d"), None)

    def test_last(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")

        self.assertEqual(table.last(fnames="username"), None)

        table.insert(object_id=5, username="a")
        table.insert(object_id=9, username="c")
        table.insert(object_id=2, username="b")

        self.assertEqual(table.last(fnames="username"), "c")
        self.assertEqual(table.last(fnames="username", where="object_id < 9"), "a")
        self.assertEqual(table.last(fnames="username", username="d"), None)

    def test_clear(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.insert(username="a")
        table.insert(username="b")
        table.clear()

        self.assertEqual(table.count(), 0)
        self.assertEqual(db.exists_table("users"), True)
        self.assertEqual(table.has_column("username"), True)

    def test_remove_column(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.add_column("email", type="string", index=True)
        table.insert(username="a", email="a@hive.pt")
        table.remove_column("email")

        self.assertEqual(table.has_column("email"), False)
        self.assertEqual(table.has_index("email"), False)
        self.assertEqual(table.has_index("email", type="btree"), False)
        self.assertEqual(table.has_column("username"), True)
        self.assertEqual(table.get(fnames="username"), "a")

        with self.assertRaises(Exception):
            table.remove_column("email")

    def test_rename(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="text")
        table.add_column("height", type="float")
        table.insert(username="11", height=42.84)
        table.change_column("username", "username_rename", type="integer")
        table.change_column("height", type="integer")

        self.assertEqual(table.has_column("username"), False)
        self.assertEqual(table.has_column("height"), True)
        self.assertEqual(table.has_column("username_rename"), True)
        self.assertEqual(table.type_column("username_rename"), "int")
        self.assertEqual(table.type_column("height"), "int")

        table = db.get_table("users")
        result = table.select(username_rename=11)
        self.assertNotEqual(len(result), 0)
        self.assertNotEqual(result[0], None)
        self.assertEqual(result[0]["username_rename"], 11)
        self.assertEqual(result[0]["height"], 43)
        self.assertEqual(type(result[0]["username_rename"]) in (int, legacy.LONG), True)
        self.assertEqual(type(result[0]["height"]) in (int, legacy.LONG), True)

    def test_create_index(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.create_index("username")
        table.create_index("username", type="btree")

        self.assertEqual(table.has_index("username"), True)
        self.assertEqual(table.has_index("username", type="btree"), True)

        with self.assertRaises(Exception):
            table.create_index("username")

        self.assertEqual(table.has_index("username"), True)

    def test_drop_index(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string", index=True)
        table.add_column("email", type="string", index=True)
        table.drop_index("username")

        self.assertEqual(table.has_index("username"), False)
        self.assertEqual(table.has_index("username", type="btree"), True)
        self.assertEqual(table.has_index("email"), True)
        self.assertEqual(table.has_index("email", type="btree"), True)

        table.drop_index("username", type="btree")

        self.assertEqual(table.has_index("username", type="btree"), False)
        self.assertEqual(table.has_column("username"), True)

        with self.assertRaises(Exception):
            table.drop_index("username")

        table.create_index("username")

        self.assertEqual(table.has_index("username"), True)

    def test_drop_index_long(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        name = "username_" + "a" * 51
        table.add_column(name, type="string", index=True)

        self.assertEqual(len("users_%s_hash" % name) > 64, True)
        self.assertEqual(table.has_index(name), True)
        self.assertEqual(table.has_index(name, type="btree"), True)

        table.drop_index(name)

        self.assertEqual(table.has_index(name), False)
        self.assertEqual(table.has_index(name, type="btree"), True)

    def test_has_index(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        other = db.create_table("accounts")
        other.add_column("username", type="string", index=True)

        self.assertEqual(table.has_index("object_id"), True)
        self.assertEqual(table.has_index("object_id", type="btree"), True)
        self.assertEqual(table.has_index("username"), False)
        self.assertEqual(table.has_index("username", type="btree"), False)
        self.assertEqual(table.has_index("password"), False)
        self.assertEqual(other.has_index("username"), True)
        self.assertEqual(other.has_index("username", type="btree"), True)

        table.create_index("username")

        self.assertEqual(table.has_index("username"), True)
        self.assertEqual(table.has_index("username", type="btree"), False)

        table.add_foreign("account")

        self.assertEqual(table.has_index("account"), True)
        self.assertEqual(table.has_index("account", type="btree"), False)

    def test_run(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")

        indexes = []

        def insert(table, index):
            if len(indexes) == 10:
                raise RuntimeError("Run not finished after 10 calls")
            indexes.append(index)
            table.insert(username="user%d" % index)

        table.run(insert, 3)

        self.assertEqual(indexes, [0, 1, 2])
        self.assertEqual(
            table.select(fnames="username", order_by=(("object_id", "asc"),)),
            ("user0", "user1", "user2"),
        )

        table.run(insert, 2, title="inserting users")

        self.assertEqual(indexes, [0, 1, 2, 0, 1])
        self.assertEqual(table.count(), 5)

        table.run(insert, 0)

        self.assertEqual(indexes, [0, 1, 2, 0, 1])

    def test_apply(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.add_column("active", type="integer")
        for index in range(25):
            table.insert(username="user%02d" % index, active=index % 2)
        expected = ["user%02d" % index for index in range(25)]

        usernames = []
        table.apply(lambda result: usernames.append(result["username"]))

        self.assertEqual(sorted(usernames), expected)

        usernames = []
        table.apply(
            lambda result: usernames.append(result["username"]),
            title="listing users",
            eager=True,
        )

        self.assertEqual(sorted(usernames), expected)

        usernames = []
        table.apply(lambda result: usernames.append(result["username"]), limit=12)

        self.assertEqual(len(usernames), 12)
        self.assertEqual(len(set(usernames)), 12)

        usernames = []
        table.apply(
            lambda result: usernames.append(result["username"]), limit=12, eager=True
        )

        self.assertEqual(len(usernames), 12)
        self.assertEqual(len(set(usernames)), 12)

        usernames = []
        table.apply(lambda result: usernames.append(result["username"]), limit=50)

        self.assertEqual(sorted(usernames), expected)

        usernames = []
        table.apply(lambda result: usernames.append(result["username"]), active=1)

        self.assertEqual(sorted(usernames), expected[1::2])

    def test_result_update(self):
        db = migratore.Migratore.get_test()
        table = db.create_table("users")
        table.add_column("username", type="string")
        table.insert(username="a")
        table.insert(username="b")

        result = table.get(fnames=("object_id", "username"), username="a")
        result.update(username='It\'s "c"')

        self.assertEqual(table.get(fnames="username", object_id=1), 'It\'s "c"')
        self.assertEqual(table.get(fnames="username", object_id=2), "b")

    def test_result_join(self):
        db = migratore.Migratore.get_test()
        users = db.create_table("users")
        users.add_column("username", type="string")
        profiles = db.create_table("profiles")
        profiles.add_column("bio", type="text")
        users.insert(username="a")
        users.insert(username="b")
        profiles.insert(object_id=1, bio="Developer")

        user = users.get(fnames=("object_id", "username"), username="a")
        profile = user.join("profiles")

        self.assertEqual(profile, dict(object_id=1, bio="Developer"))

        user = users.get(fnames=("object_id", "username"), username="b")

        self.assertEqual(user.join("profiles"), None)

        with self.assertRaises(RuntimeError):
            user.join("groups")

    def test_environ_dot_env(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        mock_data = mock.mock_open(
            read_data=b"#This is a comment\nDB_PORT=80\nDB_USER=user\n"
        )

        with mock.patch("os.path.exists", return_value=True), mock.patch(
            "builtins.open", mock_data, create=True
        ) as mock_open:
            args = []
            kwargs = {}
            migratore.Migratore._environ_dot_env(args, kwargs)

            result = kwargs["port"]
            self.assertEqual(type(result), int)
            self.assertEqual(result, 80)

            result = kwargs["username"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "user")

            self.assertEqual(len(kwargs), 2)

            self.assertEqual(mock_open.return_value.close.call_count, 1)

    def test__process_db_url(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        mock_data = mock.mock_open(
            read_data=b"DB_URL=mysql://root:pass@db.host:3000/db_name\n"
        )

        with mock.patch("os.path.exists", return_value=True), mock.patch(
            "builtins.open", mock_data, create=True
        ) as mock_open:
            args = []
            kwargs = {}
            migratore.Migratore._environ_dot_env(args, kwargs)
            migratore.Migratore._process(args, kwargs)

            result = kwargs["db_url"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "mysql://root:pass@db.host:3000/db_name")

            result = kwargs["host"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "db.host")

            result = kwargs["port"]
            self.assertEqual(type(result), int)
            self.assertEqual(result, 3000)

            result = kwargs["username"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "root")

            result = kwargs["password"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "pass")

            result = kwargs["db"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "db_name")

            self.assertEqual(len(kwargs), 6)

            self.assertEqual(mock_open.return_value.close.call_count, 1)

    def test__process_db_url_defaults(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        mock_data = mock.mock_open(read_data=b"DB_URL=mysql://db.host/db_name\n")

        with mock.patch("os.path.exists", return_value=True), mock.patch(
            "builtins.open", mock_data, create=True
        ) as mock_open:
            args = []
            kwargs = {}
            migratore.Migratore._environ_dot_env(args, kwargs)
            migratore.Migratore._process(args, kwargs)

            result = kwargs["db_url"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "mysql://db.host/db_name")

            result = kwargs["host"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "db.host")

            result = kwargs["db"]
            self.assertEqual(type(result), str)
            self.assertEqual(result, "db_name")

            self.assertEqual(len(kwargs), 3)

            self.assertEqual(mock_open.return_value.close.call_count, 1)


class BaseMocksTest(unittest.TestCase):
    def test_exist_uuid_returns_false_for_nonexistent(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()

        with mock.patch.object(db, "get_table", return_value=FakeTable(records=[])):
            result = db.exist_uuid("nonexistent-uuid")
            self.assertEqual(result, False)

    def test_exist_uuid_returns_true_for_existing(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        def get_records(where):
            if "test-uuid" in where and "success" in where:
                return [{"uuid": "test-uuid", "result": "success"}]
            return []

        db = migratore.Database()

        with mock.patch.object(
            db, "get_table", return_value=FakeTable(records=get_records)
        ):
            result = db.exist_uuid("test-uuid")
            self.assertEqual(result, True)

    def test_exist_uuid_respects_result_parameter(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        def get_records(where):
            if "test-uuid" in where and "error" in where:
                return [{"uuid": "test-uuid", "result": "error"}]
            return []

        db = migratore.Database()

        with mock.patch.object(
            db, "get_table", return_value=FakeTable(records=get_records)
        ):
            result = db.exist_uuid("test-uuid")
            self.assertEqual(result, False)

            result = db.exist_uuid("test-uuid", result="error")
            self.assertEqual(result, True)

    def test_exist_uuid_handles_none_result(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()

        with mock.patch.object(db, "get_table", return_value=FakeTable(records=None)):
            result = db.exist_uuid("any-uuid")
            self.assertEqual(result, False)

    def test_is_applied_returns_false_for_nonexistent(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()

        with mock.patch.object(db, "get_table", return_value=FakeTable(records=None)):
            result = db.is_applied("any-uuid")
            self.assertEqual(result, False)

    def test_is_applied_returns_true_for_run(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()

        with mock.patch.object(
            db,
            "get_table",
            return_value=FakeTable(records={"operation": "Run"}),
        ):
            result = db.is_applied("test-uuid")
            self.assertEqual(result, True)

    def test_is_applied_returns_false_for_rollback(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()

        with mock.patch.object(
            db,
            "get_table",
            return_value=FakeTable(records={"operation": "Rollback"}),
        ):
            result = db.is_applied("test-uuid")
            self.assertEqual(result, False)

    def test_timestamp_returns_none_when_no_rows(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()

        with mock.patch.object(db, "get_table", return_value=FakeTable(records=[])):
            result = db.timestamp()
            self.assertEqual(result, None)

    def test_timestamp_returns_latest_for_run(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()
        rows = [
            {"uuid": "uuid-2", "operation": "Run", "timestamp": 2000},
            {"uuid": "uuid-1", "operation": "Run", "timestamp": 1000},
        ]

        with mock.patch.object(db, "get_table", return_value=FakeTable(records=rows)):
            result = db.timestamp()
            self.assertEqual(result, 2000)

    def test_timestamp_ignores_rolled_back_migrations(self):
        if mock == None:
            self.skipTest("Skipping test: mock unavailable")

        db = migratore.Database()
        rows = [
            {"uuid": "uuid-2", "operation": "Rollback", "timestamp": 2000},
            {"uuid": "uuid-2", "operation": "Run", "timestamp": 2000},
            {"uuid": "uuid-1", "operation": "Run", "timestamp": 1000},
        ]

        with mock.patch.object(db, "get_table", return_value=FakeTable(records=rows)):
            result = db.timestamp()
            self.assertEqual(result, 1000)

    def test__escape(self):
        db = migratore.Database()

        self.assertEqual(db._escape(None), "null")
        self.assertEqual(db._escape(42), "42")
        self.assertEqual(db._escape(4.2), "4.2")
        self.assertEqual(db._escape("joamag"), "'joamag'")
        self.assertEqual(db._escape("it's"), "'it''s'")
        self.assertEqual(db._escape("back\\slash"), "'back\\\\slash'")
        self.assertEqual(db._escape('"quoted"'), "'\"quoted\"'")
        self.assertEqual(db._escape("\\' or 1=1"), "'\\\\'' or 1=1'")

    def test_drop_index_ignored_for_base_table(self):
        db = migratore.Database()
        table = migratore.Table(db, "users")

        result = table.drop_index("username")
        self.assertEqual(result, None)

        result = table.drop_index("username", type="btree")
        self.assertEqual(result, None)
