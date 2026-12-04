// SPDX-License-Identifier: Apache-2.0
/// <reference types="vite/client" />

declare module "*.vue" {
  import type { DefineComponent } from "vue";
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>;
  export default component;
}

declare module "@genai-cities/genie-ui/theme.css";

declare module "@genai-cities/genie-ui" {
  export { GenieBffClient, GenieChatPanel } from "../../../packages/genie-ui/src/index.ts";
  export type { ChatMetadata, ChatTurnResult, SourceDocumentChip } from "../../../packages/genie-ui/src/index.ts";
}
