/**
 * RTL bootstrap — must run before the React tree mounts.
 * Allow RTL languages, but the selected app locale owns layout direction.
 */
import { I18nManager } from "react-native";

I18nManager.allowRTL(false);
I18nManager.forceRTL(false);
