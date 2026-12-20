param([switch]$Build)
$ErrorActionPreference = 'Stop'
$frontend = Join-Path $PSScriptRoot '..\zero-one-12psi\psi-frontend'
Push-Location $frontend
try {
  & pnpm.cmd exec vue-tsc --build --pretty false
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  & pnpm.cmd exec vitest run tests/login/ src/views/HomeView.navigation.test.ts src/router/login/entry.test.ts src/views/report/report-routes.test.ts src/views/report/sales/SaleOrder.display.test.ts src/views/report/purchase/PurchaseSummary.navigation.test.ts src/plugins/http.auth.test.ts src/utils/printDocument.test.ts src/components/RoutePageBoundary.test.ts src/apis/api-regressions.test.ts src/components/warehouse/WarehouseDocumentReport.test.ts src/views/advancedSettings/summary/DataVerification.test.ts src/views/basicdata/customer/CustomerList.test.ts src/utils/customerWorkbook.test.ts src/utils/masterWorkbook.test.ts src/views/finance/masterReferences.test.ts src/apis/finance/masterData.test.ts src/views/advancedSettings/sysmanage/SystemSettings.test.ts src/views/advancedSettings/userrole/UserRoleManage.test.ts src/utils/workspaceNavigation.test.ts src/utils/tradeDocumentDefaults.test.ts src/utils/saleDraft.test.ts src/views/sales/order/SalesOrderForm.query.test.ts src/utils/purchaseDraft.test.ts src/utils/purchaseEntry.test.ts src/views/purchase/order/PurchaseOrderForm.query.test.ts
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  if ($Build) {
    & pnpm.cmd exec vite build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  }
} finally { Pop-Location }
