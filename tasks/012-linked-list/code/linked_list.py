class Node:
    def __init__(self, value):
        self.value = value
        self.next = None


class LinkedList:
    def __init__(self):
        self.head = None

    def append(self, val):
        new_node = Node(val)
        if self.head is None:
            self.head = new_node
            return
        current = self.head
        while current.next is not None:
            current = current.next
        current.next = new_node

    def prepend(self, val):
        new_node = Node(val)
        new_node.next = self.head
        self.head = new_node

    def find(self, val) -> int:
        current = self.head
        index = 0
        while current is not None:
            if current.value == val:
                return index
            current = current.next
            index += 1
        return -1

    def delete(self, val):
        if self.head is None:
            return
        if self.head.value == val:
            self.head = self.head.next
            return
        current = self.head
        while current.next is not None:
            if current.next.value == val:
                current.next = current.next.next
                return
            current = current.next

    def to_list(self) -> list:
        result = []
        current = self.head
        while current is not None:
            result.append(current.value)
            current = current.next
        return result
