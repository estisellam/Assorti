import "react-native-gesture-handler";
import "./src/bootstrap/rtl";
import "./src/locales/i18n";

import { registerRootComponent } from "expo";

import App from "./App";

registerRootComponent(App);
