# Release workflow

`skills/ty-bilibili-studio/VERSION` is the single version source. Keep the Skill's `SKILL.md` linked to it, and add user-visible changes under the matching version heading in `skills/ty-bilibili-studio/CHANGELOG.md`.

For each release:

1. Finish and verify the Skill changes. Update `VERSION` and add a dated changelog entry.
2. Run the test suite and build the package:

   ```sh
   PYTHONPATH=".:skills/ty-bilibili-studio/scripts" \
     python -X utf8 -m unittest discover -s tests -v
   python -X utf8 tools/build_release.py
   ```

3. Inspect the generated ZIP, `.sha256`, and release notes. The ZIP contains the complete `ty-bilibili-studio` Skill folder, including examples, references, scripts, and assets.
4. Commit and push the source files to `main`. Create an annotated tag named `vMAJOR.MINOR.PATCH` for the same commit, then push the tag.
5. Create a GitHub Release from that tag. Use the generated release notes as the description and attach the ZIP and its `.sha256` file.
6. Verify the Release page, tag, assets, and downloaded archive checksum. The archive can be installed by copying its `ty-bilibili-studio` folder into a skills directory.

The product homepage should only change when product-level information or installation guidance changes. The stable `/releases/latest` link points users to future versions, so ordinary Skill releases only update the changelog, tag, and Release assets.
