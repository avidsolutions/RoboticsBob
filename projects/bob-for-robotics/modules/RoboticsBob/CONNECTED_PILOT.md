# RoboticsBob pilot checklist

Use a private copy of the verified package. This alpha supports simulation and evidence review. Physical operation and enterprise writes are outside the pilot.

1. Run the [offline engineering example](docs/quickstart.md) and [three enterprise simulations](docs/enterprise.md). Save their revisions, test results, assumptions and exception records. Review [open issues](docs/enterprise-readiness.md) with the site owner.
2. In a disposable IBM Bob project, verify discovery of the RoboticsBob mode. Follow the [local command and MCP checks](OPERATING.md#connected-pilot). Keep the trial plan unscored until authenticated observations exist.
3. Use the optional [private holdout evaluator](docs/maintenance.md) on authorized, de-identified measurements. Review model drift, sensor identity, missed defects and intervention burden. Unresolved findings hold promotion.
4. Validate [review operations](docs/governance.md) on an isolated socket pair. An authenticated sandbox, site network policy and independent security review are prerequisites for tenant integration. Keep the local Maximo simulator in place until a site owner validates record identity, duplicate handling and audit controls.
5. Require an independent reviewer for the relevant [environment and operating limits](docs/environment-review.md). Record the decision, evidence, expiry and unresolved actions. A passing simulation provides no physical or production approval.
