# Updating the engineering wiki

The repository holds the reviewed Home and sidebar sources. The other pages come from the engineering guides in `docs/`. Run the following in PowerShell with Git, GitHub CLI and access to the initialized wiki.

```powershell
.\scripts\publish-wiki.ps1
```

Check the temporary clone printed by the command. Review the four linked images, both diagrams, installation steps and links to the evidence files. Merge the documentation PR and switch to the reviewed main revision before publishing with approval.

```powershell
.\scripts\publish-wiki.ps1 -Push
```

The command compares the mapped source pages with origin/main, rewrites guide links for the wiki and pushes the mapped pages to the separate wiki repository. Each preview uses a fresh clone.
