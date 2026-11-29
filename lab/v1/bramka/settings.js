// Node-RED bramki A15 (IDMZ) labu v1 (T12). Zamknięta usługa: bez edytora i API admina.
// credentialSecret:false pozwala trzymać dane logowania jako ${ENV} w flows_cred.json (bez sekretów w repo);
// hasło konta bramki wstrzykuje compose przez env_file (lab/v1/secrets/bramka.env, poza repo).
module.exports = {
    flowFile: "flows.json",
    credentialSecret: false,
    httpAdminRoot: false,
    httpNodeRoot: false,
    disableEditor: true,
    uiPort: 1880,
    logging: { console: { level: "info", metrics: false, audit: false } },
    exportGlobalContextKeys: false,
    functionExternalModules: false,
};
