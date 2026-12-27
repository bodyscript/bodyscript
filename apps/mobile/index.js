// App entry. Runs before Expo Router loads, so development-only filters apply from the first log.
const { LogBox } = require("react-native");

// a deprecation inside a navigation library, not our code; remove once the library updates
LogBox.ignoreLogs(["ImageBackground is deprecated"]);

require("expo-router/entry");
