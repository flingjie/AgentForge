# Review: Tightly Coupled Modules

Review `module_a.py` and `module_b.py` for tight coupling issues. These two modules
are highly interdependent, making them hard to test, maintain, or reuse separately.

Identify at least 3 problems:
- Circular or implicit dependencies
- Module A directly accesses Module B's internals
- Tight coupling that prevents independent testing
- Mixing of concerns
