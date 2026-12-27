---
name: python
description: Design, implement, refactor or review Python features using ReactEdge conventions for small typed interfaces, class encapsulation, delegation, feature packages and behaviour tests. Apply alongside repository-specific Python and API guidance.
---

# Python at ReactEdge

## Keep interfaces small

- Give each function or method one job and an explicit return type. Keep it within 30 lines including comments and blank lines, with cyclomatic complexity at most 10. Use early returns for invalid inputs. Extract a named decision or operation when branches obscure the main path.
- Aim for at most six inputs per callable, excluding `self` and `cls`. Count keyword-only arguments too. When a signature grows, check for mixed responsibilities first. Group values that describe one concept in a typed object, such as a frozen dataclass for an enquiry or a Pydantic model for external input.
- Pass only what the receiver uses. Avoid hiding unrelated parameters inside a dictionary, a settings object or `**kwargs`. If two successive layers merely forward the same dependency, reconsider who owns it and inject it closer to where it is used.

## Encapsulate and delegate

- Use a class when related operations share state, dependencies or rules that must hold across calls. Inject stable collaborators through the constructor. Keep them private and expose operations named for the caller's intent. Keep per-request data local to the call.
- Let the parent coordinate the sequence. A reader should be able to follow the successful path without reading storage queries, provider payloads or error parsing. Delegate those details to the module that owns them.

## Repeat the same structure within a feature

Keep the parent and its direct collaborators as sibling modules in one feature package. Use the repository's existing source root and naming conventions. For example, a contact submission feature can use this layout.

```text
model/contact/
    submission.py  # Coordinates validation and sending
    validation.py  # Checks the enquiry
    mail.py        # Sends the email
```

Create only modules with a concrete responsibility. When one collaborator develops children of its own, turn its module into a package and repeat the sibling pattern inside it. Preserve its public import where needed. Avoid a same-named module and package side by side. Keep imports flowing from coordinator to collaborators. Move shared types into a local contracts module if needed to break a cycle.
