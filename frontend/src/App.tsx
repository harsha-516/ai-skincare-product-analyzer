import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import { ToastProvider } from "./components/Toast";
import Analyze from "./pages/Analyze";
import Home from "./pages/Home";
import Ingredient from "./pages/Ingredient";
import Ingredients from "./pages/Ingredients";
import NotFound from "./pages/NotFound";
import Product from "./pages/Product";
import Products from "./pages/Products";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

/** Old *.html paths: redirect client-side, keeping the query string and hash. */
function LegacyRedirect({ to }: { to: string }) {
  const { search, hash } = useLocation();
  return <Navigate replace to={`${to}${search}${hash}`} />;
}

/** /product.html?id=X -> /products/X ; /ingredient.html?key=K -> /ingredients/K */
function LegacyDetail({ base, param, list }: { base: string; param: string; list: string }) {
  const { search, hash } = useLocation();
  const params = new URLSearchParams(search);
  const value = params.get(param);
  if (!value) return <Navigate replace to={`${list}${hash}`} />;
  params.delete(param);
  const rest = params.toString();
  return <Navigate replace to={`${base}/${encodeURIComponent(value)}${rest ? `?${rest}` : ""}${hash}`} />;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<Home />} />
              <Route path="analyze" element={<Analyze />} />
              <Route path="products" element={<Products />} />
              <Route path="products/:id" element={<Product />} />
              <Route path="ingredients" element={<Ingredients />} />
              <Route path="ingredients/:key" element={<Ingredient />} />
              <Route path="index.html" element={<LegacyRedirect to="/" />} />
              <Route path="analyze.html" element={<LegacyRedirect to="/analyze" />} />
              <Route path="products.html" element={<LegacyRedirect to="/products" />} />
              <Route path="product.html" element={<LegacyDetail base="/products" param="id" list="/products" />} />
              <Route path="ingredients.html" element={<LegacyRedirect to="/ingredients" />} />
              <Route path="ingredient.html" element={<LegacyDetail base="/ingredients" param="key" list="/ingredients" />} />
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </QueryClientProvider>
  );
}
