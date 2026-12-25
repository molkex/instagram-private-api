/** Remote signing client communicating with the local or cloud signing daemon */
import { SignedRequestResponse } from "./types";
import { ServerError, AuthError, QuotaExceededError, RateLimitError } from "./errors";

export const DEFAULT_SIGN_URL =
  (typeof process !== "undefined" && process.env?.SIGN_URL) || "https://sign.54-38-243-162.nip.io";

export const DEFAULT_UPGRADE_URL = "https://t.me/ig_private_api_bot?start=upgrade";
export const SDK_VERSION = "ig-ts-2.1.0";

export class RemoteSigner {
  private signingServer: string;
  private apiKey: string;
  private devicePreset: string;

  constructor(signingServer: string = DEFAULT_SIGN_URL, apiKey: string = "", devicePreset: string = "iphone_15_pro") {
    this.signingServer = signingServer.replace(/\/$/, "");
    this.apiKey = apiKey;
    this.devicePreset = devicePreset;
  }

  private authHeaders(): Record<string, string> {
    return {
      "Content-Type": "application/json",
      "X-SDK-Version": SDK_VERSION,
      ...(this.apiKey ? { Authorization: `Bearer ${this.apiKey}`, "X-API-Key": this.apiKey } : {}),
    };
  }

  private async throwForSigningError(res: Response): Promise<never> {
    if (res.status === 401 || res.status === 403) {
      throw new AuthError(`Signing daemon authorization failed: HTTP ${res.status}`);
    }
    if (res.status === 402) {
      let data: any = {};
      try {
        data = await res.json();
      } catch {
        data = {};
      }
      const upgradeUrl = data?.upgrade_url || DEFAULT_UPGRADE_URL;
      throw new QuotaExceededError(
        `Signing quota exceeded on plan '${data?.plan || "free"}' (limit=${data?.limit}, remaining=${data?.remaining}). Run /upgrade in @ig_private_api_bot (${upgradeUrl}).`,
        { ...data, upgrade_url: upgradeUrl }
      );
    }
    if (res.status === 429) {
      throw new RateLimitError("Signing server rate limit reached (HTTP 429).");
    }
    throw new ServerError(`Signing daemon error: HTTP ${res.status}`, res.status);
  }

  public async getQuota(): Promise<Record<string, any>> {
    const res = await fetch(`${this.signingServer}/v1/auth/check`, {
      method: "GET",
      headers: this.authHeaders(),
    });
    if (!res.ok) {
      await this.throwForSigningError(res);
    }
    return (await res.json()) as Record<string, any>;
  }

  public async signRequest(
    endpoint: string,
    method: string = "POST",
    body?: Record<string, any>,
    platform: "instagram" | "threads" = "instagram"
  ): Promise<SignedRequestResponse> {
    const payload = {
      api_key: this.apiKey,
      device_preset: this.devicePreset,
      endpoint,
      method: method.toUpperCase(),
      platform,
      body: body || {}
    };

    try {
      const res = await fetch(`${this.signingServer}/v1/sign`, {
        method: "POST",
        headers: this.authHeaders(),
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        await this.throwForSigningError(res);
      }

      return (await res.json()) as SignedRequestResponse;
    } catch (err: any) {
      if (
        err instanceof AuthError ||
        err instanceof QuotaExceededError ||
        err instanceof RateLimitError ||
        err instanceof ServerError
      ) {
        throw err;
      }
      // Fallback local signature mock for standalone development
      return this.fallbackLocalSign(endpoint, method, body, platform);
    }
  }

  private fallbackLocalSign(
    endpoint: string,
    method: string,
    body?: Record<string, any>,
    platform: string = "instagram"
  ): SignedRequestResponse {
    const isIos = this.devicePreset.includes("iphone");
    const isThreads = platform === "threads";
    const ua = isIos
      ? `${isThreads ? "Barcelona" : "Instagram"} 446.0.0.32.78 (iPhone16,1; iOS 17_6_1; en_US; en-US; scale=3.00; 1179x2556; 918451028) AppleWebKit/420+`
      : `${isThreads ? "Barcelona 446.0.0.32.78" : "Instagram 446.0.0.49.77"} Android (34/14; 480dpi; 1344x2992; Google/google; Pixel 8 Pro; husky; husky; en_US; 385211304)`;

    const appId = isThreads ? "1546306509211461" : isIos ? "124024574287414" : "567067343352427";

    const headers: Record<string, string> = {
      "User-Agent": ua,
      "X-IG-App-ID": appId,
      "X-IG-Connection-Type": "WIFI",
      "Accept-Language": "en-US,en;q=0.9",
      "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"
    };
    if (!isIos) {
      headers["X-IG-Capabilities"] = isThreads ? "36r/F/8=" : "3brTv10=";
    }

    return {
      headers,
      signed_body: body || {}
    };
  }
}
