#!/usr/bin/env bash
# Trava do plugin: SKILL.md cabe no que sobrevive a uma compactação de contexto, todo arquivo
# citado em SKILL.md ou references/ existe, nenhum termo vazado de projeto/stack entra no plugin
# público, e os testes unitários passam. Roda antes de cada commit (ver .githooks/pre-commit).
set -u
export LC_ALL=C.UTF-8
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
limite="${SKILL_MAX_CHARS:-19000}"
falhas=0

check_refs_in_file() {
  local md="$1"
  local skill_dir="$2"
  local rel="${md#"$root"/}"
  local ref
  # 1) Referências locais à skill (ou à raiz do plugin): `references/...` ou `scripts/...`
  for ref in $(grep -oE '`(references|scripts)/[A-Za-z0-9._/-]+`' "$md" | tr -d '`' | sort -u); do
    if [ ! -e "$skill_dir/$ref" ] && [ ! -e "$root/$ref" ]; then
      echo "ERRO $rel cita $ref, que não existe."
      falhas=$((falhas + 1))
    fi
  done
  # 2) Referências qualificadas por outra skill do plugin: `<skill>/references/...` ou `<skill>/scripts/...`
  for ref in $(grep -oE '`[a-z0-9-]+/(references|scripts)/[A-Za-z0-9._/-]+`' "$md" | tr -d '`' | sort -u); do
    if [ ! -e "$root/skills/$ref" ]; then
      echo "ERRO $rel cita $ref, que não existe em skills/."
      falhas=$((falhas + 1))
    fi
  done
}

for skill in "$root"/skills/*/SKILL.md; do
  dir="$(dirname "$skill")"; nome="$(basename "$dir")"
  chars="$(wc -m < "$skill" | tr -d ' ')"
  if [ "$chars" -gt "$limite" ]; then
    echo "ERRO $nome/SKILL.md: $chars caracteres, teto $limite. Mova detalhe para references/."
    falhas=$((falhas + 1))
  fi
  # o corte da compactação foi medido em caracteres; quem o mede em bytes usa 20000: vale o mais apertado
  bytes="$(wc -c < "$skill" | tr -d ' ')"
  if [ "$bytes" -ge 20000 ]; then
    echo "ERRO $nome/SKILL.md: $bytes bytes, teto 20000. Mova detalhe para references/."
    falhas=$((falhas + 1))
  fi
  head -1 "$skill" | grep -q '^---$' && grep -q '^name: ' "$skill" && grep -q '^description:' "$skill" || {
    echo "ERRO $nome/SKILL.md: frontmatter sem name ou description."; falhas=$((falhas + 1)); }
  check_refs_in_file "$skill" "$dir"
  if [ -d "$dir/references" ]; then
    for refdoc in "$dir"/references/*.md; do
      [ -f "$refdoc" ] || continue
      check_refs_in_file "$refdoc" "$dir"
    done
  fi
done

hook="$root/hooks/session-start.md"
if [ -f "$hook" ]; then
  hook_chars="$(wc -m < "$hook" | tr -d ' ')"
  hook_bytes="$(wc -c < "$hook" | tr -d ' ')"
  if [ "$hook_chars" -gt 3000 ]; then
    echo "ERRO hooks/session-start.md: $hook_chars caracteres, teto 3000 (entra em toda sessão)."
    falhas=$((falhas + 1))
  fi
  if [ "$hook_bytes" -ge 3200 ]; then
    echo "ERRO hooks/session-start.md: $hook_bytes bytes, teto 3200 (entra em toda sessão)."
    falhas=$((falhas + 1))
  fi
fi

# Trava contra vazamento de termos de projeto, cliente ou stack específica no repositório público
leak_pattern='evolution-webhook|auto_pilot_crm|HybridFit|hybrid fit|supabase_realtime_admin|\bVemig\b|\bAsaas\b|\bSenna\b|\bSilvia\b|\bvitest\b|\bbunx\b|supabase\.co'
leak_hits="$(grep -rnIEi --exclude-dir=__pycache__ "$leak_pattern" "$root/skills" "$root/hooks" || true)"
if [ -n "$leak_hits" ]; then
  echo "ERRO termo vazado de projeto/stack encontrado sob skills/ ou hooks/:"
  echo "$leak_hits"
  falhas=$((falhas + 1))
fi

# Testes unitários do plugin (test_suite.py agrega subpastas com hífen, ex.: tests/plan-lint, tests/spec-lint)
if [ -d "$root/tests" ]; then
  # Os testes criam repositórios temporários. O hook de commit exporta o índice
  # do plugin, que não pode receber entradas de nenhum desses repositórios.
  unset GIT_INDEX_FILE GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
  if [ -f "$root/tests/test_suite.py" ]; then
    if ! python3 -m unittest discover -s "$root/tests" -p 'test_suite.py'; then
      echo "ERRO suíte de testes falhou em tests/."
      falhas=$((falhas + 1))
    fi
  else
    test_dirs="$(find "$root/tests" -name 'test_*.py' -exec dirname {} \; | sort -u)"
    if [ -n "$test_dirs" ]; then
      while IFS= read -r tdir; do
        [ -n "$tdir" ] || continue
        if ! python3 -m unittest discover -s "$tdir" -p 'test_*.py'; then
          echo "ERRO suíte de testes falhou em ${tdir#"$root"/}."
          falhas=$((falhas + 1))
        fi
      done <<< "$test_dirs"
    fi
  fi
fi

if [ "$falhas" -gt 0 ]; then echo "check-skills: $falhas problema(s)."; exit 1; fi
echo "check-skills: ok."
