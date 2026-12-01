# Contributing

Pull requests are welcome. The blueprint is one file, `espresso.yaml`; keep the README in step with what it does, and keep the input keys unchanged so that existing automations keep working.

## Check your change

Both checks run on every push and pull request. Run the commands from the repository root.

### Behaviour

The tests in `tests/` load the blueprint into a Home Assistant test instance, drive its triggers and check what it switches and sends. They need **Python 3.14** and were run on Linux.

```sh
python3.14 -m venv .venv
.venv/bin/pip install -r tests/requirements.txt
.venv/bin/python -m pytest -c tests/pytest.ini tests
```

A warning that `libturbojpeg` cannot be loaded is harmless here.

When you change what the blueprint does, add or adjust a test in `tests/test_blueprint.py`, and see it fail without your change. `BLUEPRINT=path/to/other.yaml` in front of the last command tests another copy of the blueprint.

### YAML

`yamllint` does not know Home Assistant's `!input` tag, so lint a copy with the tag replaced:

```sh
.venv/bin/pip install yamllint
sed -E 's/!input ([A-Za-z0-9_]+)/"__input_\1__"/g' espresso.yaml |
  .venv/bin/yamllint --strict --config-data '{extends: default, rules: {indentation: disable, line-length: disable, document-start: disable, truthy: disable, trailing-spaces: disable, comments-indentation: disable, comments: disable}}' -
```

No output means it passed. The [validation workflow](.github/workflows/validate-blueprint.yml) also checks that every `!input` is declared.

## Report a bug

Use the **Bug report** form under [Issues](https://github.com/lasharor/espresso-blueprint/issues/new/choose). Remove private data from anything you paste.

## License

Contributions are under the [GNU General Public License v3.0](LICENSE), like the rest of the project.
