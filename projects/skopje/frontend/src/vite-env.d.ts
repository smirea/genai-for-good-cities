// SPDX-License-Identifier: Apache-2.0
/// <reference types="vite/client" />

declare module "*.vue" {
  import type { DefineComponent } from "vue";
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>;
  export default component;
}

declare module "@genai-cities/genie-ui/theme.css";

declare module "@genai-cities/genie-ui" {
  export { GenieBffClient } from "../../../../packages/genie-ui/src/apiClient.ts";
  export type { ChatLabels, ChatMetadata, ChatTurnResult, SourceDocumentChip } from "../../../../packages/genie-ui/src/apiClient.ts";
  import type { DefineComponent } from "vue";
  export const GenieChatPanel: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>;
}
