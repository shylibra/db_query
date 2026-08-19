import { ConfigProvider, App as AntdApp, theme } from "antd";
import { Home } from "./pages/Home";
import "@refinedev/antd/dist/reset.css";

// Ocean Blue theme - all-blue skin
const oceanBlueTheme = {
  algorithm: theme.defaultAlgorithm,
  token: {
    colorPrimary: '#2E6CF6',
    colorSuccess: '#2BB673',
    colorWarning: '#F4B740',
    colorError: '#FF5C7A',
    colorInfo: '#3D7BFF',
    colorBgBase: '#E8F0FB',
    colorBgContainer: '#FFFFFF',
    colorBgElevated: '#FFFFFF',
    colorBgLayout: '#E8F0FB',
    colorBgSpotlight: 'rgba(46, 108, 246, 0.10)',
    colorFillSecondary: '#D2E0F8',
    colorFillTertiary: '#B8CDF2',
    colorFillQuaternary: '#D9E6FB',
    colorText: '#0F254E',
    colorTextSecondary: '#506A99',
    colorTextTertiary: '#819AC9',
    colorBorder: '#3D7BFF',
    colorBorderSecondary: '#B9CBF0',
    borderRadius: 4,
    fontSize: 15,
    fontFamily: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    fontSizeHeading1: 32,
    fontSizeHeading2: 24,
    fontSizeHeading3: 18,
    lineHeight: 1.5,
    lineHeightHeading: 1.25,
  },
  components: {
    Button: {
      borderRadius: 4,
      controlHeight: 40,
      fontSize: 14,
      fontWeight: 700,
      primaryShadow: '0 6px 14px rgba(46, 108, 246, 0.28)',
      defaultBg: '#FFFFFF',
      defaultBorderColor: '#3D7BFF',
      defaultColor: '#1D3F85',
    },
    Input: {
      borderRadius: 4,
      controlHeight: 40,
      fontSize: 15,
      activeBg: '#F1F6FE',
    },
    Card: {
      borderRadius: 6,
      boxShadow: '0 2px 10px rgba(41, 80, 160, 0.10)',
    },
    Table: {
      borderRadius: 4,
      fontSize: 15,
      headerBg: '#E2ECFB',
      headerColor: '#0F254E',
      rowHoverBg: '#EBF2FE',
    },
    Tree: {
      fontSize: 14,
    },
    Tabs: {
      itemSelectedColor: '#0F254E',
      inkBarColor: '#2E6CF6',
      itemHoverColor: '#2E6CF6',
    },
  },
};

function App() {
  return (
    <ConfigProvider theme={oceanBlueTheme}>
      <AntdApp>
        <Home />
      </AntdApp>
    </ConfigProvider>
  );
}

export default App;
