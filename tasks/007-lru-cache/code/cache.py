class Node:
    """Doubly linked list node to store key-value pair"""
    def __init__(self, key: int, value: int):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class LRUCache:
    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = {}  # key -> Node
        
        # Dummy head and tail nodes for easier manipulation
        self.head = Node(0, 0)  # Least recently used
        self.tail = Node(0, 0)  # Most recently used
        
        # Connect head and tail
        self.head.next = self.tail
        self.tail.prev = self.head

    def _remove(self, node: Node) -> None:
        """Remove a node from the doubly linked list"""
        prev_node = node.prev
        next_node = node.next
        prev_node.next = next_node
        next_node.prev = prev_node

    def _add_to_tail(self, node: Node) -> None:
        """Add a node right before the tail (most recently used)"""
        prev_node = self.tail.prev
        prev_node.next = node
        node.prev = prev_node
        node.next = self.tail
        self.tail.prev = node

    def _move_to_tail(self, node: Node) -> None:
        """Move existing node to the most recently used position"""
        self._remove(node)
        self._add_to_tail(node)

    def get(self, key: int) -> int:
        """Retrieve an item, returns -1 if not found"""
        if key in self.cache:
            node = self.cache[key]
            # Move to most recently used
            self._move_to_tail(node)
            return node.value
        return -1

    def put(self, key: int, value: int) -> None:
        """Insert or update an item, evicting LRU item when at capacity"""
        if key in self.cache:
            # Update existing key
            node = self.cache[key]
            node.value = value
            self._move_to_tail(node)
        else:
            # Add new key
            if len(self.cache) >= self.capacity:
                # Evict the least recently used (head.next)
                lru_node = self.head.next
                self._remove(lru_node)
                del self.cache[lru_node.key]
            
            # Create and add new node
            new_node = Node(key, value)
            self.cache[key] = new_node
            self._add_to_tail(new_node)
