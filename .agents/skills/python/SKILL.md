---
name: python
description: Design, implement, refactor or review Python features using ReactEdge conventions for small typed interfaces, encapsulation, composition, feature packages and behaviour tests. Apply alongside repository-specific Python and API guidance.
---

# Python at ReactEdge

## Keep interfaces small

- Give each function or method one job and an explicit return type. Keep it within 30 lines including comments and blank lines, with cyclomatic complexity at most 10. Use early returns for invalid inputs. Extract a named decision or operation when branches obscure the main path.
- Aim for at most six inputs per callable, excluding `self` and `cls`. Count keyword-only arguments too. When a signature grows, check for mixed responsibilities first. Group values that describe one concept in a typed object, such as a frozen dataclass for an enquiry or a Pydantic model for external input.
- Pass only what the receiver uses. Avoid hiding unrelated parameters inside a dictionary, a settings object or `**kwargs`. If two successive layers merely forward the same dependency, reconsider who owns it and inject it closer to where it is used.

## Encapsulation and composition

- Use a class when related operations share state, dependencies or rules that must hold across calls. Inject stable collaborators through the constructor. Keep them private and expose operations named for the caller's intent. Keep per-request data local to the call.
- Compose a parent class from smaller classes that each own a clear responsibility. The parent can hold their data, coordinate their behaviour or delegate work to them.

## Give helpers a clear owner

- Use the noun in a helper’s name to identify a possible owner and the verb to name the operation. Extract a class when the subject has its own rules.
- For example, `Settings._check_hostname(host, origins)` checks both hostname syntax and whether each origin matches the host. Let `Settings` call `HostnameValidator.validate(host, origins)` and keep those two checks in separate private methods on `HostnameValidator`.
- Keep simple helpers on the class that owns the rule. Use an instance method when it needs instance data and consider a private `@staticmethod` when all inputs are explicit.

## One class per file

- Define at most one class per Python file.
- Group a parent class and its feature-specific components in a folder named after the parent file without the `.py` extension. Place the parent file and each component file side by side inside it.
- Repeat this pattern when a component has parts of its own.

```text
model/contact/submission/
    submission.py  # ContactSubmission coordinates the work
    validation.py  # SubmissionValidator checks the enquiry
    mail.py        # EnquirySender sends the email
```

To preserve an existing public import, re-export the parent class from the folder’s `__init__.py`. Keep imports flowing from the parent to its components.
