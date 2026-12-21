from pydantic import BaseModel, Field

class PatchEdit(BaseModel):
    # One small, exact edit: find this text, replace it with that text.
    # Mirrors the memory tool's old_str/new_str pattern on purpose: it's a
    # format that's easy for a model to produce and easy for code to check.
    old_str: str = Field(min_length=1)
    new_str: str  # may be empty, to delete old_str entirely


class ProposedFix(BaseModel):
    edits: list[PatchEdit]
    explanation: str = Field(min_length=10)


class PatchError(Exception):
    pass


def apply_patch(source: str, fix: ProposedFix) -> str:
    # Applies every edit in order. Each old_str must appear EXACTLY ONCE in
    # the text as it stands at that point (not the original start, so edits
    # can build on each other) -- same rule as the memory tool's str_replace,
    # for the same reason: zero or multiple matches means "I don't know
    # exactly what I'm changing," which is not safe to apply automatically.
    text = source
    for i, edit in enumerate(fix.edits):
        count = text.count(edit.old_str)
        if count == 0:
            raise PatchError(f"edit {i}: old_str not found in the source")
        if count > 1:
            raise PatchError(f"edit {i}: old_str appears {count} times, must be unique")
        text = text.replace(edit.old_str, edit.new_str, 1)
    return text