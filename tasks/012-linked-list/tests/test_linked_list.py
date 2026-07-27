from linked_list import LinkedList


def test_append_and_to_list():
    ll = LinkedList()
    ll.append(1)
    ll.append(2)
    ll.append(3)
    assert ll.to_list() == [1, 2, 3]


def test_prepend():
    ll = LinkedList()
    ll.append(2)
    ll.prepend(1)
    assert ll.to_list() == [1, 2]


def test_find():
    ll = LinkedList()
    ll.append("a")
    ll.append("b")
    ll.append("c")
    assert ll.find("b") == 1
    assert ll.find("z") == -1


def test_delete():
    ll = LinkedList()
    ll.append(1)
    ll.append(2)
    ll.append(3)
    ll.delete(2)
    assert ll.to_list() == [1, 3]


def test_delete_only_node():
    ll = LinkedList()
    ll.append(42)
    ll.delete(42)
    assert ll.to_list() == []
