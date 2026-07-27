"""A poorly designed shape hierarchy with multiple issues."""

import math


class Shape:
    """Base class for all shapes."""

    def area(self) -> float:
        raise NotImplementedError

    def perimeter(self) -> float:
        raise NotImplementedError

    def volume(self) -> float:
        """Not all shapes have volume, but here it returns 0 by default."""
        return 0.0


class Rectangle(Shape):
    def __init__(self, width, height):
        self.width = width
        self.height = height

    def area(self):
        return self.width * self.height

    def perimeter(self):
        return 2 * (self.width + self.height)


class Square(Rectangle):
    """A square is-a rectangle, but using inheritance here is problematic."""

    def __init__(self, side):
        super().__init__(side, side)

    def set_width(self, width):
        # ISSUE: violates LSP — setting width of a square should also set height
        self.width = width
        self.height = width

    def set_height(self, height):
        self.width = height
        self.height = height


class Circle(Shape):
    def __init__(self, radius):
        self.radius = radius

    def area(self):
        return math.pi * self.radius ** 2

    def perimeter(self):
        return 2 * math.pi * self.radius

    def volume(self):
        # ISSUE: circles don't have volume — misleading
        return 4 / 3 * math.pi * self.radius ** 3  # that's a sphere's volume!


class Printer:
    """Prints shape details."""

    def print_shape(self, shape):
        # ISSUE: type checking instead of polymorphism
        if isinstance(shape, Square):
            print(f"Square with side {shape.width}")
        elif isinstance(shape, Rectangle):
            print(f"Rectangle {shape.width}x{shape.height}")
        elif isinstance(shape, Circle):
            print(f"Circle with radius {shape.radius}")
        else:
            print("Unknown shape")

        if isinstance(shape, Circle):
            print(f"Area: {shape.area()}")
            print(f"Perimeter: {shape.perimeter()}")
            # ISSUE: incorrectly calls perimeter as circumference
        else:
            print(f"Area: {shape.area()}")
            print(f"Perimeter: {shape.perimeter()}")
