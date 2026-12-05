// DG 前端 ESLint（v2 不变量 I1/I5 的机器门禁）
// I1：依赖单向 app→pages→widgets→features→entities→shared，用 import/no-restricted-paths 的 zones 表达。
// I5：禁止 querySelector / innerHTML / dangerouslySetInnerHTML（React 外写 DOM 会与状态树脱节）。
import js from '@eslint/js';
import tseslint from 'typescript-eslint';
import globals from 'globals';
import pluginReact from 'eslint-plugin-react';
import pluginReactHooks from 'eslint-plugin-react-hooks';
import pluginReactRefresh from 'eslint-plugin-react-refresh';
import pluginImport from 'eslint-plugin-import';

export default [
  { ignores: ['dist/', 'node_modules/', 'scripts/*.mjs', 'src/**/*.gen.ts'] },

  js.configs.recommended,
  ...tseslint.configs.recommended,
  pluginReact.configs.flat.recommended,

  {
    files: ['**/*.{js,mjs,cjs,ts,jsx,tsx}'],
    plugins: {
      'react-hooks': pluginReactHooks,
      'react-refresh': pluginReactRefresh,
      import: pluginImport,
    },
    languageOptions: {
      parser: tseslint.parser,
      parserOptions: {
        ecmaVersion: 'latest',
        sourceType: 'module',
        ecmaFeatures: { jsx: true },
      },
      globals: { ...globals.browser },
    },
    settings: {
      react: { version: 'detect' },
      'import/resolver': {
        typescript: { project: './tsconfig.app.json' },
        node: { extensions: ['.js', '.jsx', '.ts', '.tsx'] },
      },
      'import/parsers': { '@typescript-eslint/parser': ['.ts', '.tsx'] },
    },
    rules: {
      semi: ['error', 'always'],
      quotes: ['error', 'single', { avoidEscape: true }],
      indent: ['error', 2, { SwitchCase: 1 }],

      ...pluginReactHooks.configs.recommended.rules,
      // W0 基线：存量组件允许非组件导出，W6 再收紧。
      'react-refresh/only-export-components': 'off',
      'react/jsx-uses-react': 'off',
      'react/react-in-jsx-scope': 'off',
      'react/prop-types': 'off',

      '@typescript-eslint/no-unused-vars': [
        'warn',
        {
          argsIgnorePattern: '^_',
          varsIgnorePattern: '^_',
          caughtErrorsIgnorePattern: '^_',
        },
      ],
      // W0 存量豁免（只减不增，W4 清理）：见 docs/FRONTEND_BUILD.md §1.3。
      '@typescript-eslint/ban-ts-comment': 'error',
      '@typescript-eslint/no-explicit-any': 'error',
      'no-irregular-whitespace': 'off',
      'react-hooks/exhaustive-deps': 'off',

      // I1 依赖单向（zones：target 不可 from 导入）
      'import/no-restricted-paths': [
        'error',
        {
          zones: [
            { target: './src/shared', from: './src/app' },
            { target: './src/shared', from: './src/pages' },
            { target: './src/shared', from: './src/widgets' },
            { target: './src/shared', from: './src/features' },
            { target: './src/shared', from: './src/entities' },
            { target: './src/entities', from: './src/app' },
            { target: './src/entities', from: './src/pages' },
            { target: './src/entities', from: './src/widgets' },
            { target: './src/entities', from: './src/features' },
            { target: './src/features', from: './src/app' },
            { target: './src/features', from: './src/pages' },
            { target: './src/features', from: './src/widgets' },
            { target: './src/widgets', from: './src/app' },
            { target: './src/widgets', from: './src/pages' },
            { target: './src/pages', from: './src/app' },
          ],
        },
      ],

      // I5 反模式：0 处原生 DOM 注入
      'no-restricted-syntax': [
        'error',
        {
          selector: "CallExpression[callee.property.name='querySelector']",
          message: 'I5：禁止 querySelector，用 React ref/状态。',
        },
        {
          selector: "MemberExpression[property.name='innerHTML']",
          message: 'I5：禁止 innerHTML，用 React 渲染。',
        },
        {
          selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
          message: 'I5：禁止 dangerouslySetInnerHTML。',
        },
      ],
    },
  },
];