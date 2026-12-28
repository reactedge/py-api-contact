---
name: python
description: Design, implement, refactor or review Python features using ReactEdge conventions for small typed interfaces, encapsulation, composition, feature packages and behaviour tests. Apply alongside repository-specific Python and API guidance.
---

# Python at ReactEdge

## Choose meaningful names

- Give every variable and class a name that makes its purpose clear to someone reading the file where it is defined. Name variables for what they represent and classes for the responsibility they own.
- Use the shortest name that stays clear in context. For example, when a file handles both Turnstile and Brevo responses, use `verification_response` and `delivery_response` so readers can tell them apart.

## Keep interfaces small

- Give each function or method one job and an explicit return type. Keep it within 30 lines including comments and blank lines, with cyclomatic complexity at most 10. Use early returns for invalid inputs. Extract a named decision or operation when branches obscure the main path.
- Aim for at most six inputs per callable, excluding `self` and `cls`. Count keyword-only arguments too. When a signature grows, check for mixed responsibilities first. Group values that describe one concept in a typed object, such as a frozen dataclass for an enquiry or a Pydantic model for external input.
- Pass only what the receiver uses. Avoid hiding unrelated parameters inside a dictionary, a settings object or `**kwargs`. If two successive layers merely forward the same dependency, reconsider who owns it and inject it closer to where it is used.

## Encapsulation and composition

- Use a class when related operations share state, dependencies or rules that must hold across calls. Inject stable collaborators through the constructor. Keep them private and expose operations named for the caller's intent. Keep per-request data local to the call.
- Compose a parent class from smaller classes that each own a clear responsibility. The parent can hold their data, coordinate their behaviour or delegate work to them.

## Handler ownership

- Apply the same rules for class ownership, encapsulation and readability to route handlers, exception handlers and callbacks. Register the owning class’s method directly with the framework.
- Use an instance method when the handler needs instance state or constructor dependencies. Use a static method when the framework supplies all inputs. For example, register `ContactError.handle` and let the exception instance build its response.

## Avoid helpers

- Start with standalone helper functions. Identify the responsibility, name a class after its owner and use the action as the method name.
- For example, replace `_check_site(...)` with `Site.verify(...)`. Place `Site` in `config/site.py` alongside `config/config.py`. Use `class Site(Config)` when a site is a specialised configuration. Use composition when `Config` contains sites.
- Repeat the review inside existing classes. If a method name blurs who owns the responsibility and what action it performs, extract that responsibility into its own class and give the method a clear verb.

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
