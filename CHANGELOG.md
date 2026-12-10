
# Task 2
## Changed
### CI
- Pin Python to 3.15 in CI and `requires-python`
- Pin `actions/checkout` and `actions/setup-python` to full commit SHAs
- Restrict workflow token to `permissions: contents: read`
- Add `lint` (ruff check + ruff format --check) and `typecheck` (ty) jobs
    - And fix a few style errors
- Remove the PR title to the greeting step to fix script injection

### General
- Move dependencies from `requirements.txt` into `pyproject.toml` (dev tools in the `dev` dependency group)
 
# Task 1
## Added
### Documentation
- Assignment doc: Describes what to do
- repo-link: has a link to the github repo of this project


### General
- Changelog: Changes of this project
