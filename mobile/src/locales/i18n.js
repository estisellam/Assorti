"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
const i18next_1 = require("i18next");
const react_i18next_1 = require("react-i18next");
const he_json_1 = require("./he.json");
void i18next_1.default.use(react_i18next_1.initReactI18next).init({
    resources: {
        he: { translation: he_json_1.default },
    },
    lng: "he",
    fallbackLng: "he",
    supportedLngs: ["he"],
    interpolation: {
        escapeValue: false,
    },
    react: {
        useSuspense: false,
    },
});
exports.default = i18next_1.default;
