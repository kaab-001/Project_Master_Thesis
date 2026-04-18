from __future__ import annotations

from typing import Any, Dict, List


class TaskGenerator:
    def build_nested_taxonomy(self, tags: List[str]) -> List[Dict[str, Any]]:
        tree: Dict[str, Dict] = {}

        for tag in tags:
            parts = tag.split("/")
            current = tree
            for part in parts:
                if part not in current:
                    current[part] = {}
                current = current[part]

        def to_list(d: Dict[str, Dict]) -> List[Dict[str, Any]]:
            return [
                {"value": k, "children": to_list(v)} if v else {"value": k}
                for k, v in d.items()
            ]

        return to_list(tree)

    def generate_task(
        self,
        metadata: Dict[str, Any],
        image_url: str,
        filename: str,
        os_module,  # kept for compatibility, not used
    ) -> Dict[str, Any]:
        # Tags and nested taxonomy
        tags: List[str] = metadata.get("tags", [])
        nested_tags = self.build_nested_taxonomy(tags)
        taxonomy_arr = [tag.split("/") for tag in tags]

        # Fields from metadata
        image_title = filename
        description = metadata.get("description") or "No description available."
        sha256 = metadata.get("sha256")

        # Data block that Label Studio shows
        data: Dict[str, Any] = {
            "image": image_url,
            "filename": image_title,
            "description": description,
            "tagsNested": nested_tags,
        }
        if sha256:
            data["sha256"] = sha256

        return {
            "data": data,
            "annotations": [
                {
                    "result": [
                        {
                            "from_name": "tags",   # must match your LS config
                            "to_name": "image",    # must match your LS config
                            "type": "taxonomy",
                            "value": {
                                "taxonomy": taxonomy_arr,
                            },
                        }
                    ]
                }
            ],
        }
