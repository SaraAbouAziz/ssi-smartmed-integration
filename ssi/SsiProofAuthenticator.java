package ssi;

import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.jboss.logging.Logger;
import org.keycloak.authentication.AuthenticationFlowContext;
import org.keycloak.authentication.AuthenticationFlowError;
import org.keycloak.authentication.authenticators.directgrant.AbstractDirectGrantAuthenticator;
import org.keycloak.models.AuthenticationExecutionModel.Requirement;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.RealmModel;
import org.keycloak.models.SingleUseObjectProvider;
import org.keycloak.models.UserModel;
import org.keycloak.provider.ProviderConfigProperty;
import org.keycloak.util.JsonSerialization;

/** Keycloak gives a token only after checking the SSI proof on the Verifier by itself. */
public class SsiProofAuthenticator extends AbstractDirectGrantAuthenticator {

    private static final Logger LOG = Logger.getLogger("ssi");
    private static final HttpClient HTTP =
            HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    @Override
    public void authenticate(AuthenticationFlowContext context) {
        try {
            check(context);
        } catch (Exception error) {
            deny(context, "the check failed: " + error);
        }
    }

    private void check(AuthenticationFlowContext context) throws Exception {
        Map<String, String> config = context.getAuthenticatorConfig().getConfig();
        long maxAge = Long.parseLong(config.get("max_age_seconds"));

        // 1. The request must contain the number of a proof
        String text = context.getHttpRequest().getDecodedFormParameters().getFirst("pres_ex_id");
        if (text == null) {
            deny(context, "no proof in the request");
            return;
        }
        String id = UUID.fromString(text).toString();
        LOG.infof("[SSI] 1/7 proof number received: %s...", id.substring(0, 8));

        // 2. Keycloak reads the proof from the Verifier, not from the caller
        URI address = URI.create(config.get("verifier_url") + "/present-proof-2.0/records/" + id);
        HttpResponse<String> answer = send(HttpRequest.newBuilder(address).GET());
        if (answer.statusCode() != 200) {
            deny(context, "the Verifier does not know this proof");
            return;
        }
        LOG.info("[SSI] 2/7 proof read from the Verifier");
        JsonNode record = JsonSerialization.mapper.readTree(answer.body());

        // 3. The proof must be finished and verified
        if (!record.path("role").asText().equals("verifier")
                || !record.path("state").asText().equals("done")
                || !record.path("verified").asText().equals("true")) {
            deny(context, "the proof is not verified (state: " + record.path("state").asText() + ")");
            return;
        }
        LOG.info("[SSI] 3/7 the proof is verified");

        // 4. The license must be signed with the key of the Ministry
        JsonNode proof = record.path("by_format").path("pres").path("indy");
        JsonNode licenses = proof.path("identifiers");
        String expected = config.get("cred_def_id");
        if (licenses.size() != 1 || !licenses.get(0).path("cred_def_id").asText().equals(expected)) {
            deny(context, "the license is not signed by the Ministry");
            return;
        }
        LOG.info("[SSI] 4/7 the license is signed by the Ministry");

        // 5. The proof must be recent
        Instant created = Instant.parse(record.path("created_at").asText());
        long age = Duration.between(created, Instant.now()).toSeconds();
        if (age > maxAge) {
            deny(context, "the proof is too old: " + age + " seconds, the maximum is " + maxAge);
            return;
        }
        LOG.infof("[SSI] 5/7 the proof is recent: %d seconds", age);

        // 6. The license must not be revoked: Keycloak reads the last change on the ledger
        if ("off".equals(config.get("revocation_url"))) {
            LOG.warn("[SSI] 6/7 SKIPPED: this kind of license cannot be revoked");
        } else {
            JsonNode license = licenses.get(0);
            if (!license.path("timestamp").isNumber()) {
                deny(context, "nobody checked if the license was revoked");
                return;
            }
            String registry = URLEncoder.encode(license.path("rev_reg_id").asText(), StandardCharsets.UTF_8);
            URI ledger = URI.create(config.get("revocation_url") + "/last-change?registry=" + registry);
            HttpResponse<String> change = send(HttpRequest.newBuilder(ledger).GET());
            if (change.statusCode() != 200) {
                deny(context, "the ledger does not answer about the revocations");
                return;
            }
            long lastChange = JsonSerialization.mapper.readTree(change.body()).path("time").asLong(Long.MAX_VALUE);
            if (license.path("timestamp").asLong() < lastChange) {
                deny(context, "the wallet used an old list of the revocations");
                return;
            }
            LOG.info("[SSI] 6/7 the license is not revoked, with the newest list of the ledger");
        }

        // 7. The proof can be used only once
        SingleUseObjectProvider used = context.getSession().getProvider(SingleUseObjectProvider.class);
        if (!used.putIfAbsent("ssi-proof-" + id, maxAge + 60)) {
            deny(context, "the proof was already used");
            return;
        }
        send(HttpRequest.newBuilder(address).DELETE());
        LOG.info("[SSI] 7/7 first use of this proof: now it is cancelled");

        // The email comes from the license: find the Keycloak user who has it
        String email = proof.path("requested_proof").path("revealed_attr_groups")
                .path("medico").path("values").path("email").path("raw").asText();
        UserModel user = context.getSession().users().getUserByEmail(context.getRealm(), email);
        if (user == null || !user.isEnabled()) {
            deny(context, "no active user has the email of the license");
            return;
        }
        LOG.infof("[SSI] ALLOWED: token for the user '%s'", user.getUsername());
        context.setUser(user);
        context.success();
    }

    private HttpResponse<String> send(HttpRequest.Builder request) throws Exception {
        return HTTP.send(request.timeout(Duration.ofSeconds(10)).build(),
                HttpResponse.BodyHandlers.ofString());
    }

    private void deny(AuthenticationFlowContext context, String reason) {
        LOG.warnf("[SSI] DENIED: %s", reason);
        context.failure(AuthenticationFlowError.INVALID_CREDENTIALS,
                errorResponse(401, "invalid_grant", reason));
    }

    // ---------- What Keycloak needs to know about this component ----------
    @Override
    public String getId() {
        return "ssi-proof";
    }

    @Override
    public String getDisplayType() {
        return "SSI proof";
    }

    @Override
    public String getHelpText() {
        return "Checks an SSI proof on the Verifier agent before giving a token.";
    }

    @Override
    public String getReferenceCategory() {
        return null;
    }

    @Override
    public Requirement[] getRequirementChoices() {
        return new Requirement[] {Requirement.REQUIRED};
    }

    @Override
    public boolean isConfigurable() {
        return true;
    }

    @Override
    public List<ProviderConfigProperty> getConfigProperties() {
        return List.of(
                property("verifier_url", "Verifier address", "Admin API of the Verifier agent"),
                property("cred_def_id", "Credential definition", "The only accepted license"),
                property("max_age_seconds", "Maximum age", "Seconds after which a proof expires"),
                property("revocation_url", "Revocation service", "Reads the ledger. Write off only if a license cannot be revoked"));
    }

    private static ProviderConfigProperty property(String name, String label, String help) {
        return new ProviderConfigProperty(name, label, help, ProviderConfigProperty.STRING_TYPE, null);
    }

    @Override
    public boolean requiresUser() {
        return false;
    }

    @Override
    public boolean configuredFor(KeycloakSession session, RealmModel realm, UserModel user) {
        return true;
    }

    @Override
    public boolean isUserSetupAllowed() {
        return false;
    }

    @Override
    public void setRequiredActions(KeycloakSession session, RealmModel realm, UserModel user) {
    }
}
