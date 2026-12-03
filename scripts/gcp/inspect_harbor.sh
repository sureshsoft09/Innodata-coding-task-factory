#!/usr/bin/env bash
# Print what we need to know about the installed Harbor version's task format (run on the VM).
cd ~/task-factory && source .venv/bin/activate
H=$(python -c "import harbor, os; print(os.path.dirname(harbor.__file__))")
echo "== harbor package: $H"
echo "== top-level commands"; harbor --help 2>&1 | sed -n '/Commands/,$p' | head -30
echo "== harbor run --help (options)"; harbor run --help 2>&1 | grep -E "^\s*(│\s*)?-" | head -60
echo "== tasks subcommands"; harbor tasks --help 2>&1 | sed -n '/Commands/,$p' | head -20
echo "== task config model files"; grep -rlE "class .*(TaskConfig|VerifierConfig|EnvironmentConfig)" "$H" | head
echo "== reward / logs paths"; grep -rhoE "/logs/[a-z_/]+(\.txt|\.json)?" "$H" | sort | uniq -c | sort -rn | head -15
echo "== tests/solution mount points"; grep -rhoE "\"/(tests|solution|oracle|app|workspace)[a-z_/]*\"" "$H" | sort | uniq -c | sort -rn | head -15
