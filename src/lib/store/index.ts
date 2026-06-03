import { RequestStore } from "./RequestStore";
import { MockStore } from "./MockStore";
import { SharePointStore } from "./SharePointStore";

// Factory: escolhe o backend conforme STORAGE_DRIVER. Mantemos um singleton
// por processo para reaproveitar token/cache do SharePoint.
let instance: RequestStore | undefined;

export function getStore(): RequestStore {
  if (instance) return instance;

  const driver = (process.env.STORAGE_DRIVER ?? "mock").toLowerCase();

  if (driver === "sharepoint") {
    instance = new SharePointStore({
      tenantId: required("SP_TENANT_ID"),
      clientId: required("SP_CLIENT_ID"),
      clientSecret: required("SP_CLIENT_SECRET"),
      hostname: required("SP_HOSTNAME"),
      sitePath: required("SP_SITE_PATH"),
      listName: process.env.SP_LIST_NAME || "Reclass e Accrual Requests",
    });
  } else {
    instance = new MockStore();
  }

  return instance;
}

function required(name: string): string {
  const v = process.env[name];
  if (!v) {
    throw new Error(
      `Variavel de ambiente ${name} e obrigatoria quando STORAGE_DRIVER=sharepoint.`,
    );
  }
  return v;
}
