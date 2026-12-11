#!/usr/bin/env bash
# Regenerate patches/ from the current state of third_party/, then verify each one round-trips.
#
# ★ WHY THIS EXISTS. The patches are the release: pinning submodules at their upstream commits
#   discards every fix in them, and several stages cannot run without those fixes. But a patch
#   file goes stale the moment anyone edits a third_party file, and nothing notices -- you get a
#   release that looks complete and reproduces none of your changes. Run this after any edit
#   under third_party/, and in CI if there ever is one.
#
# Usage:  tools/refresh_patches.sh            regenerate and verify
#         tools/refresh_patches.sh --check    verify only, non-zero exit if stale
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHECK_ONLY=0
[ "${1:-}" = "--check" ] && CHECK_ONLY=1

# ★★★★★ EVERY REPO THAT HAS A PATCH, NOT JUST THE ONES WITH AN UNCOMMITTED DIFF.
#   Until 2026-12-11 this listed only repos where `git diff` was non-empty, which hid the
#   defect below completely: 8 of the 9 patched repos have their changes COMMITTED inside the
#   submodule, so `git diff` is empty there and `--check` skipped them and reported healthy.
#   It was blind to 63 of the 65 patched files.
REPOS=$(cd "$HERE/third_party" && for d in */; do
          r=${d%/}; [ -e "$r/.git" ] || continue
          if [ -f "$HERE/patches/$r.patch" ] || [ -n "$(cd "$r" && git diff --name-only 2>/dev/null)" ]; then
            echo "$r"
          fi
        done)

rc=0
total=0
for r in $REPOS; do
  p="$HERE/patches/$r.patch"
  if [ "$CHECK_ONLY" = 1 ]; then
    if [ ! -f "$p" ]; then
      printf 'STALE   %-30s no patch file, but the tree is modified\n' "$r"; rc=1; continue
    fi
    # ★ DO NOT TEST THIS WITH `git apply --reverse` (fixed 2026-11-09). The old comment here
    #   claimed "a patch that reverses cleanly against the working tree is exactly that tree's
    #   diff". IT IS NOT. Reverse-apply only checks the hunks the patch ALREADY HAS, so a patch
    #   that is missing an entire later edit still reverses cleanly and reports OK. Compare the
    #   patch against a freshly generated diff instead -- that is exact, and it is the same
    #   command the write branch below uses, so the two cannot disagree.
    # ★ IGNORE THE `index` LINE, and that is not laziness (fixed 2026-12-06). git abbreviates
    #   blob hashes to whatever length the repository currently needs, so the SAME content
    #   exports as `index 4302ff81..9e0c1ed5` on one day and `index 4302ff810..9e0c1ed58` on
    #   another. Comparing it reported BEHAVIOR-1K STALE while `git apply --check` against a
    #   pristine tree was CLEAN -- i.e. the patch was correct and the checker was wrong, and
    #   its advice ("rerun without --check") produced a no-op churn commit every time the
    #   abbreviation moved. `git apply` resolves the object, so the length never matters to it.
    # ★ THE COMMITTED CASE IS NORMAL, NOT STALE. In 8 of the 9 patched repos our changes are
    #   COMMITTED inside the submodule, so `git diff` is legitimately empty while the patch is
    #   full. Calling that STALE would paint a healthy tree red for ever -- the "a check that
    #   refuses known-good work is worse than no check" failure this project already records.
    if [ -z "$(cd "$HERE/third_party/$r" && git diff)" ] && [ -s "$p" ]; then
      n=$(grep -c '^diff --git' "$p"); total=$((total+n))
      printf 'OK      %-30s %3d files (committed in the submodule)\n' "$r" "$n"
    elif (cd "$HERE/third_party/$r" && git diff | grep -v '^index ' \
          | diff -q - <(grep -v '^index ' "$p") >/dev/null 2>&1); then
      n=$(grep -c '^diff --git' "$p"); total=$((total+n))
      printf 'OK      %-30s %3d files\n' "$r" "$n"
    else
      # ★ THE ADVICE HAS TO MATCH WHAT THE WRITE PATH WILL ACTUALLY DO. "Rerun without
      #   --check" is right only when the patch would not SHRINK; in a repo whose changes are
      #   committed, a rerun is refused, so telling the reader to rerun sends them in a circle.
      _pn=$(grep -c '^+' "$p")
      _dn=$(cd "$HERE/third_party/$r" && git diff | grep -c '^+')
      if [ "$_dn" -lt "$_pn" ]; then
        printf 'STALE   %-30s working tree differs, and a rerun would DROP %d of %d lines\n' \
               "$r" "$((_pn-_dn))" "$_pn"
        echo "        Our changes here are COMMITTED in the submodule, so \`git diff\` shows only"
        echo "        your new edit. Capture it with:  cd third_party/$r && git diff <the commit"
        echo "        before ours> > ../../patches/$r.patch   -- and remember a clone takes this"
        echo "        repo from the PINNED COMMIT, so commit it here and re-record the gitlink."
      else
        printf 'STALE   %-30s patch does not match the working tree -- rerun without --check\n' "$r"
      fi
      rc=1
    fi
  else
    # ★★★★★ REFUSE TO SHRINK A PATCH. `git diff` shows only UNCOMMITTED changes, and in 8 of
    #   the 9 patched repos ours are COMMITTED inside the submodule -- so regenerating would
    #   have replaced a 23-file patch with an empty one and reported "wrote 0 files" as
    #   success. MEASURED 2026-12-11, before this guard: a plain run of this script would have
    #   destroyed 63 of the 65 patched files across 8 repos.
    #   A patch is the only record of what a CLONE needs, so losing it is unrecoverable
    #   without this repository's own history.
    _new=$(cd "$HERE/third_party/$r" && git diff)
    # ★ COUNT ADDED LINES, NOT FILES. A file-count test passes while the content of that
    #   file is gutted: sam2-momasplat's patch is 1 file / 31 added lines, and an uncommitted
    #   one-line edit also reports 1 file -- so the count said "no shrink" while a rerun would
    #   have dropped 30 lines of committed change. Measure the quantity that is actually lost.
    _nnew=$(printf '%s' "$_new" | grep -c '^+')
    _nold=0; [ -f "$p" ] && _nold=$(grep -c '^+' "$p")
    if [ "$_nnew" -lt "$_nold" ]; then
      printf 'REFUSED %-30s would drop %d of %d added lines -- NOT overwritten\n' \
             "$r" "$((_nold-_nnew))" "$_nold"
      echo "        Our changes there are COMMITTED in the submodule, so \`git diff\` cannot see"
      echo "        them. Regenerating would discard the patch. To capture a NEW edit in such a"
      echo "        repo, diff against the commit before ours and append, or commit it there and"
      echo "        leave the patch alone. Force with REFRESH_ALLOW_SHRINK=1 if you truly mean it."
      if [ "${REFRESH_ALLOW_SHRINK:-0}" != "1" ]; then rc=1; total=$((total+_nold)); continue; fi
    fi
    printf '%s\n' "$_new" > "$p"
    n=$(grep -c '^diff --git' "$p"); total=$((total+n))
    printf 'wrote   %-30s %3d files\n' "$r" "$n"
  fi
done
echo "---"
echo "$total modified files across $(echo "$REPOS" | grep -c .) repositories"

# ★ UNTRACKED FILES ARE INVISIBLE TO EVERY CHECK ABOVE, AND THAT IS THE BIGGER HOLE.
#   `git diff` reports modifications to TRACKED files only, so a file that was never `git add`ed
#   cannot appear in a patch and cannot be flagged as stale -- the release simply ships without
#   it. Found 2026-11-09: `processing_utils/episode_qc.py` (the whole episode QC, referenced in
#   five places) and `object-gsplat/examples/datasets/__init__.py` were both in this state.
#   Fix an entry here with `git add -N <file>` in that repo, which makes `git diff` include it.
untracked_total=0
for d in "$HERE"/third_party/*/; do
  r=$(basename "$d")
  [ -e "$d/.git" ] || continue
  u=$(cd "$d" && git ls-files --others --exclude-standard 2>/dev/null \
        | grep -E '\.(py|sh)$' | grep -vE '\.bak|__pycache__|/logs/|scratch' )
  n=$(echo "$u" | grep -c .)
  if [ "$n" -gt 0 ]; then
    untracked_total=$((untracked_total+n))
    printf 'UNTRACKED %-28s %3d code file(s) NO patch can carry:\n' "$r" "$n"
    echo "$u" | sed 's/^/            /'
  fi
done
if [ "$untracked_total" -gt 0 ]; then
  echo "---"
  echo "$untracked_total untracked code file(s). If the release needs one, \`git add -N\` it"
  echo "in its repo so \`git diff\` -- and therefore the patch -- can see it."
fi
[ "$rc" != 0 ] && echo "SOME PATCHES ARE STALE. notes/modifications.md quotes the file count; update it too."
exit $rc
