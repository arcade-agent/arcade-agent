"""The import matches a Kotlin name but belongs to a different language family."""

import impl.TextReport


class Preview:
    def render(self) -> str:
        return impl.TextReport.render()
