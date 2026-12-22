import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { AuthProvider } from './context/AuthContext';
import { ModeProvider } from './context/ModeContext';
import { AuthPage } from './pages/AuthPage';
import { CookbookPage } from './pages/CookbookPage';
import { DashboardPage } from './pages/DashboardPage';
import { KitchenHomePage } from './pages/KitchenHomePage';
import { KitchenRecipePage } from './pages/KitchenRecipePage';
import { LandingPage } from './pages/LandingPage';
import { MummyModePage } from './pages/MummyModePage';
import { MummyModePickerPage } from './pages/MummyModePickerPage';
import { RecipeDetailsPage } from './pages/RecipeDetailsPage';
import { RecipeGenerationPage } from './pages/RecipeGenerationPage';
import { UploadAnalyzePage } from './pages/UploadAnalyzePage';

export function App() {
  return (
    <AuthProvider>
      <ModeProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<KitchenHomePage />} />
              <Route path="/login" element={<AuthPage initialMode="login" />} />
              <Route path="/signup" element={<AuthPage initialMode="signup" />} />
              <Route path="/dish/:slug" element={<KitchenRecipePage />} />
              <Route path="/cook" element={<MummyModePickerPage />} />
              <Route path="/cook/recipe/:recipeId" element={<MummyModePage />} />
              <Route path="/cook/:slug" element={<MummyModePage />} />
              <Route path="/landing" element={<LandingPage />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/analyze" element={<UploadAnalyzePage />} />
              <Route path="/jobs/:jobId" element={<RecipeGenerationPage />} />
              <Route path="/recipes/:recipeId" element={<RecipeDetailsPage />} />
              <Route path="/cookbook" element={<CookbookPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ModeProvider>
    </AuthProvider>
  );
}

export default App;
