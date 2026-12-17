# Development workflow

Before pushing a new version, verify the latest main CI run succeeded. Develop on a feature branch and run unit tests and the demo render locally when possible. Open a pull request; require successful CI on its latest head before merging. Never merge a failed or pending check. Verify main CI after merging. Keep production assets and credentials out of Git. Document actual capabilities and limitations; tag releases only after validation.
