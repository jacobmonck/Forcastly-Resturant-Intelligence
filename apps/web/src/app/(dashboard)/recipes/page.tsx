"use client";

import { useState } from "react";
import { createColumnHelper } from "@tanstack/react-table";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { ChefHat, Plus, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { DataTable } from "@/components/tables/data-table";
import { EmptyState } from "@/components/empty-states/empty-state";
import { ErrorState } from "@/components/error-states/error-state";
import { NoBusinessState } from "@/components/empty-states/no-business-state";
import { PageHeader } from "@/components/layout/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  useCreateIngredient,
  useCreateRecipe,
  useIngredients,
  useRecipes,
} from "@/features/recipes/hooks";
import { useItems } from "@/features/items/hooks";
import { useActiveBusinessId } from "@/lib/active-business";
import { ApiError } from "@/lib/api/errors";
import { formatDate } from "@/lib/formatters";
import type { Ingredient, Recipe } from "@/types/api";

const ingredientSchema = z.object({
  name: z.string().min(1),
  unit: z.string().min(1),
  external_ref: z.string().optional(),
});
type IngredientForm = z.infer<typeof ingredientSchema>;

const recipeSchema = z.object({
  item_id: z.string().min(1, "Pick an item"),
  name: z.string().min(1),
  yield_units: z.coerce.number().positive(),
  components: z
    .array(
      z.object({
        ingredient_id: z.string().min(1),
        quantity: z.coerce.number().positive(),
        unit: z.string().min(1),
      }),
    )
    .min(1, "Add at least one component"),
});
type RecipeForm = z.infer<typeof recipeSchema>;

const ingredientCols = createColumnHelper<Ingredient>();
const recipeCols = createColumnHelper<Recipe>();

export default function RecipesPage() {
  const businessId = useActiveBusinessId();
  const [ingredientOpen, setIngredientOpen] = useState(false);
  const [recipeOpen, setRecipeOpen] = useState(false);

  const ingredients = useIngredients(businessId, { page_size: 500 });
  const recipes = useRecipes(businessId, { page_size: 200 });
  const items = useItems(businessId, { page_size: 500 });

  const createIngredient = useCreateIngredient(businessId ?? "");
  const createRecipe = useCreateRecipe(businessId ?? "");

  const ingredientForm = useForm<IngredientForm>({
    resolver: zodResolver(ingredientSchema),
    defaultValues: { name: "", unit: "g" },
  });
  const recipeForm = useForm<RecipeForm>({
    resolver: zodResolver(recipeSchema),
    defaultValues: {
      yield_units: 1,
      components: [{ ingredient_id: "", quantity: 1, unit: "g" }],
      name: "",
    },
  });

  if (!businessId) {
    return (
      <div className="space-y-6">
        <PageHeader title="Recipes" />
        <NoBusinessState />
      </div>
    );
  }

  const onCreateIngredient = async (v: IngredientForm) => {
    try {
      await createIngredient.mutateAsync({
        name: v.name,
        unit: v.unit,
        external_ref: v.external_ref || null,
      });
      toast.success("Ingredient added");
      ingredientForm.reset({ name: "", unit: "g" });
      setIngredientOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not create ingredient");
    }
  };

  const onCreateRecipe = async (v: RecipeForm) => {
    try {
      await createRecipe.mutateAsync({
        item_id: v.item_id,
        name: v.name,
        yield_units: v.yield_units,
        components: v.components,
      });
      toast.success("Recipe created");
      recipeForm.reset({
        yield_units: 1,
        components: [{ ingredient_id: "", quantity: 1, unit: "g" }],
        name: "",
        item_id: "",
      });
      setRecipeOpen(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Could not create recipe");
    }
  };

  const components = recipeForm.watch("components") ?? [];

  const ingredientColumns = [
    ingredientCols.accessor("name", {
      header: "Name",
      cell: (c) => <span className="font-medium">{c.getValue()}</span>,
    }),
    ingredientCols.accessor("unit", { header: "Unit" }),
    ingredientCols.accessor("external_ref", {
      header: "External ref",
      cell: (c) => c.getValue() ?? "—",
    }),
    ingredientCols.accessor("created_at", {
      header: "Created",
      cell: (c) => formatDate(c.getValue()),
    }),
  ];

  const recipeColumns = [
    recipeCols.accessor("name", {
      header: "Name",
      cell: (c) => <span className="font-medium">{c.getValue()}</span>,
    }),
    recipeCols.accessor("item_id", {
      header: "Item",
      cell: (c) =>
        items.data?.items.find((i) => i.id === c.getValue())?.name ?? c.getValue().slice(0, 8),
    }),
    recipeCols.accessor("yield_units", { header: "Yield" }),
    recipeCols.display({
      id: "n",
      header: "Components",
      cell: (c) => c.row.original.components.length,
    }),
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Recipes"
        description="Map menu items to ingredient quantities. The ordering engine uses recipes to translate forecast units into ingredient demand."
      />

      <Tabs defaultValue="recipes">
        <TabsList>
          <TabsTrigger value="recipes">Recipes</TabsTrigger>
          <TabsTrigger value="ingredients">Ingredients</TabsTrigger>
        </TabsList>

        <TabsContent value="recipes">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Recipes</CardTitle>
                <CardDescription>One recipe per item.</CardDescription>
              </div>
              <Dialog open={recipeOpen} onOpenChange={setRecipeOpen}>
                <DialogTrigger asChild>
                  <Button>
                    <Plus className="h-4 w-4" /> New recipe
                  </Button>
                </DialogTrigger>
                <DialogContent className="max-w-2xl">
                  <DialogHeader>
                    <DialogTitle>Create recipe</DialogTitle>
                    <DialogDescription>
                      Define yield units and the ingredient mix that produces them.
                    </DialogDescription>
                  </DialogHeader>
                  <form onSubmit={recipeForm.handleSubmit(onCreateRecipe)} className="space-y-4">
                    <div className="grid grid-cols-2 gap-3">
                      <div className="space-y-2">
                        <Label>Item</Label>
                        <Select onValueChange={(v) => recipeForm.setValue("item_id", v)}>
                          <SelectTrigger>
                            <SelectValue placeholder="Pick an item" />
                          </SelectTrigger>
                          <SelectContent>
                            {items.data?.items.map((i) => (
                              <SelectItem key={i.id} value={i.id}>
                                {i.name}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        {recipeForm.formState.errors.item_id && (
                          <p className="text-xs text-destructive">
                            {recipeForm.formState.errors.item_id.message}
                          </p>
                        )}
                      </div>
                      <div className="space-y-2">
                        <Label htmlFor="recipe-name">Recipe name</Label>
                        <Input id="recipe-name" {...recipeForm.register("name")} />
                      </div>
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="yield_units">Yield units</Label>
                      <Input
                        id="yield_units"
                        type="number"
                        step="0.01"
                        {...recipeForm.register("yield_units")}
                      />
                    </div>
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <Label>Components</Label>
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            recipeForm.setValue("components", [
                              ...components,
                              { ingredient_id: "", quantity: 1, unit: "g" },
                            ])
                          }
                        >
                          <Plus className="h-4 w-4" /> Add row
                        </Button>
                      </div>
                      <div className="space-y-2">
                        {components.map((c, idx) => (
                          <div key={idx} className="grid grid-cols-[1fr_5rem_5rem_2rem] gap-2">
                            <Select
                              value={c.ingredient_id}
                              onValueChange={(v) =>
                                recipeForm.setValue(`components.${idx}.ingredient_id`, v)
                              }
                            >
                              <SelectTrigger>
                                <SelectValue placeholder="Ingredient" />
                              </SelectTrigger>
                              <SelectContent>
                                {ingredients.data?.items.map((i) => (
                                  <SelectItem key={i.id} value={i.id}>
                                    {i.name}
                                  </SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                            <Input
                              type="number"
                              step="0.01"
                              {...recipeForm.register(`components.${idx}.quantity` as const)}
                            />
                            <Input
                              placeholder="unit"
                              {...recipeForm.register(`components.${idx}.unit` as const)}
                            />
                            <Button
                              type="button"
                              variant="ghost"
                              size="icon"
                              onClick={() =>
                                recipeForm.setValue(
                                  "components",
                                  components.filter((_, j) => j !== idx),
                                )
                              }
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        ))}
                      </div>
                      {recipeForm.formState.errors.components && (
                        <p className="text-xs text-destructive">
                          {recipeForm.formState.errors.components.message as string}
                        </p>
                      )}
                    </div>
                    <DialogFooter>
                      <DialogClose asChild>
                        <Button type="button" variant="outline">
                          Cancel
                        </Button>
                      </DialogClose>
                      <Button type="submit" disabled={createRecipe.isPending}>
                        {createRecipe.isPending ? "Saving…" : "Save recipe"}
                      </Button>
                    </DialogFooter>
                  </form>
                </DialogContent>
              </Dialog>
            </CardHeader>
            <CardContent>
              {recipes.isError ? (
                <ErrorState error={recipes.error} onRetry={() => recipes.refetch()} />
              ) : !recipes.isLoading && recipes.data?.items.length === 0 ? (
                <EmptyState
                  icon={ChefHat}
                  title="No recipes yet"
                  description="Add at least one ingredient, then create a recipe linking it to a menu item."
                />
              ) : (
                <DataTable
                  columns={recipeColumns}
                  data={recipes.data?.items}
                  isLoading={recipes.isLoading}
                  emptyMessage="No recipes."
                />
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="ingredients">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <div>
                <CardTitle>Ingredients</CardTitle>
                <CardDescription>Raw ingredients used by recipes and ordering.</CardDescription>
              </div>
              <Dialog open={ingredientOpen} onOpenChange={setIngredientOpen}>
                <DialogTrigger asChild>
                  <Button>
                    <Plus className="h-4 w-4" /> New ingredient
                  </Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Create ingredient</DialogTitle>
                  </DialogHeader>
                  <form
                    onSubmit={ingredientForm.handleSubmit(onCreateIngredient)}
                    className="space-y-4"
                  >
                    <div className="space-y-2">
                      <Label>Name</Label>
                      <Input {...ingredientForm.register("name")} />
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <div className="space-y-2">
                        <Label>Unit</Label>
                        <Input {...ingredientForm.register("unit")} />
                      </div>
                      <div className="space-y-2">
                        <Label>External ref</Label>
                        <Input {...ingredientForm.register("external_ref")} />
                      </div>
                    </div>
                    <DialogFooter>
                      <DialogClose asChild>
                        <Button type="button" variant="outline">
                          Cancel
                        </Button>
                      </DialogClose>
                      <Button type="submit" disabled={createIngredient.isPending}>
                        {createIngredient.isPending ? "Saving…" : "Save"}
                      </Button>
                    </DialogFooter>
                  </form>
                </DialogContent>
              </Dialog>
            </CardHeader>
            <CardContent>
              {ingredients.isError ? (
                <ErrorState error={ingredients.error} onRetry={() => ingredients.refetch()} />
              ) : !ingredients.isLoading && ingredients.data?.items.length === 0 ? (
                <EmptyState
                  icon={ChefHat}
                  title="No ingredients yet"
                  description="Add ingredients before defining recipes."
                />
              ) : (
                <DataTable
                  columns={ingredientColumns}
                  data={ingredients.data?.items}
                  isLoading={ingredients.isLoading}
                  emptyMessage="No ingredients."
                />
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
