# Task Spec: Review Class Hierarchy Design

## Known Issues

1. LSP violation: `Square` subclasses `Rectangle` but overrides `set_width`/`set_height` to mutate both dimensions, breaking the `Rectangle` contract.
2. Misleading API: `Circle.volume()` returns the volume of a sphere (`4/3 * pi * r^3`), though a 2D circle has no volume.
3. Poor polymorphism: `Printer.print_shape` dispatches on `isinstance` checks instead of polymorphic methods.
