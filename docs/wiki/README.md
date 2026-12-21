# Wiki publication

Create the initial page in the [GitHub Wiki](https://github.com/ahmershahdev/auditfletch/wiki) so the separate wiki Git repository is accessible. Run the following from the repository root with an authenticated GitHub CLI:

```powershell
.\scripts\publish-wiki.ps1
.\scripts\publish-wiki.ps1 -Push
```

The first command prepares a reviewable temporary wiki clone; the second publishes current canonical documentation and sidebar. Unrelated wiki pages remain untouched. Update and republish pages as milestones close.
