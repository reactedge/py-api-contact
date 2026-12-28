import json


class ConsumerMap:
    @classmethod
    def parse(cls, value: object) -> object:
        # Decode after source selection so an environment override replaces the entire map.
        if isinstance(value, str):
            return json.loads(value, object_pairs_hook=cls._unique_keys)
        return value

    @staticmethod
    def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
        entries = dict(pairs)
        if len(entries) != len(pairs):
            raise ValueError("Duplicate key in CONSUMERS")
        return entries
