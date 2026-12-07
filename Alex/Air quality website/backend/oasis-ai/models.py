from django.db import models

model = LinearRegression()              # make an empty model
model.fit(X_train, y_train)             # TRAIN: find the best weights on the training data
predictions = model.predict(X_test)     # TEST: predict hours it has never seen
model_mae = mean_absolute_error(y_test, predictions)

print("\nBaseline MAE:", round(baseline_mae, 2), "µg/m³")
print("Model MAE:   ", round(model_mae, 2), "µg/m³")
improvement = (baseline_mae - model_mae) / baseline_mae * 100
print("The model is", round(improvement, 1), "% better than the simple guess")

# The "recipe" of the model: one weight per input
print("\nWeights of the model:")
for name, weight in zip(X_train.columns, model.coef_):
    print(f"  {name:<15} {weight:7.3f}")
print(f"  {'starting number':<15} {model.intercept_:7.3f}")

# Create your models here.
