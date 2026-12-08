"""Model metaclass for collecting fields and resolving table names."""

from typing import Any, Dict
from .fields import Field


class ModelMeta(type):
    """Metaclass that collects Field attributes and builds the model's field map.

    When you write::

        class Student(Model):
            name = StringField(max_length=100)
            age = IntegerField()

    the metaclass gathers ``name`` and ``age`` into ``Student._fields``, sets
    ``Student._table_name`` to ``"student"`` (the lowercased class name), and
    removes the Field objects from the class so they don't shadow instance
    attributes.
    """

    def __new__(mcs, name: str, bases: tuple, attrs: Dict[str, Any], **kwargs):
        # Skip the base Model class itself
        if name == "Model" and not bases:
            return super().__new__(mcs, name, bases, attrs)

        # Collect Field instances declared as class attributes
        fields: Dict[str, Field] = {}
        for key in list(attrs.keys()):
            value = attrs[key]
            if isinstance(value, Field):
                value.name = key
                fields[key] = value
                # Remove the Field object from class attributes
                attrs.pop(key)

        # Determine table name (explicit __tablename__ or lowercased class name)
        table_name = attrs.get("__tablename__", name.lower())

        # Find primary keys
        primary_keys = [k for k, f in fields.items() if f.primary_key]
        if len(primary_keys) > 1:
            raise TypeError(f"Model '{name}' cannot have more than one primary key.")

        attrs["_fields"] = fields
        attrs["_table_name"] = table_name
        attrs["_primary_key"] = primary_keys[0] if primary_keys else None

        return super().__new__(mcs, name, bases, attrs)