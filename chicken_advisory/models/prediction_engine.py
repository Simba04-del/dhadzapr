import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import json

class PredictionEngine:
    def __init__(self):
        self.demand_model = None
        self.risk_model = None
        self.location_encoder = LabelEncoder()
        self.season_encoder = LabelEncoder()
        self.production_type_encoder = LabelEncoder()
        self.training_data = None
        
        # Initialize and train models
        self._generate_training_data()
        self._train_models()
    
    def _generate_training_data(self):
        """Generate realistic training data for Zimbabwe chicken farming"""
        np.random.seed(42)
        
        # Define realistic demand patterns for different locations, seasons, and production types
        demand_patterns = {
            ('Harare', 'summer', 'broiler'): (8500, 800),
            ('Harare', 'winter', 'broiler'): (6200, 600),
            ('Harare', 'summer', 'layer'): (3200, 400),
            ('Harare', 'winter', 'layer'): (3800, 350),
            ('Seke', 'summer', 'broiler'): (2100, 300),
            ('Seke', 'winter', 'broiler'): (1600, 250),
            ('Seke', 'summer', 'layer'): (850, 120),
            ('Seke', 'winter', 'layer'): (1000, 150),
            ('Murehwa', 'summer', 'broiler'): (1800, 250),
            ('Murehwa', 'winter', 'broiler'): (1350, 200),
            ('Murehwa', 'summer', 'layer'): (680, 100),
            ('Murehwa', 'winter', 'layer'): (820, 130)
        }
        
        # Generate 800 rows of training data
        data = []
        for i in range(800):
            location = np.random.choice(['Harare', 'Seke', 'Murehwa'])
            season = np.random.choice(['summer', 'winter'])
            production_type = np.random.choice(['broiler', 'layer'])
            month = np.random.randint(1, 13)
            
            # Get base demand pattern and add noise
            base_demand = demand_patterns[(location, season, production_type)]
            demand = int(np.random.normal(base_demand[0], base_demand[1]))
            demand = max(100, demand)  # Ensure minimum demand
            
            # Price patterns
            if production_type == 'broiler':
                base_price = 6.50
                if season == 'winter':
                    base_price += 0.5
                avg_price = round(np.random.normal(base_price, 0.5), 2)
                avg_price = max(5.50, min(7.50, avg_price))
            else:  # layer
                base_price = 8.00
                if season == 'summer':
                    base_price += 0.5
                avg_price = round(np.random.normal(base_price, 0.5), 2)
                avg_price = max(7.00, min(9.00, avg_price))
            
            # Risk level based on demand with some noise
            if demand > 5000:
                risk_base = 'low'
            elif demand > 2000:
                risk_base = 'medium'
            else:
                risk_base = 'high'
            
            # Add noise to risk level
            risk_levels = ['low', 'medium', 'high']
            weights = {'low': [0.7, 0.25, 0.05], 'medium': [0.2, 0.6, 0.2], 'high': [0.05, 0.25, 0.7]}
            risk_level = np.random.choice(risk_levels, p=weights[risk_base])
            
            data.append({
                'location': location,
                'season': season,
                'month': month,
                'production_type': production_type,
                'demand': demand,
                'avg_price': avg_price,
                'risk_level': risk_level
            })
        
        self.training_data = pd.DataFrame(data)
    
    def _train_models(self):
        """Train demand prediction and risk classification models"""
        # Prepare features
        df = self.training_data.copy()
        
        # Encode categorical variables
        df['location_enc'] = self.location_encoder.fit_transform(df['location'])
        df['season_enc'] = self.season_encoder.fit_transform(df['season'])
        df['production_type_enc'] = self.production_type_encoder.fit_transform(df['production_type'])
        
        # Features for models
        features = ['location_enc', 'season_enc', 'month', 'production_type_enc']
        X = df[features]
        
        # Train demand prediction model
        y_demand = df['demand']
        self.demand_model = RandomForestRegressor(n_estimators=100, random_state=42)
        self.demand_model.fit(X, y_demand)
        
        # Train risk classification model
        y_risk = df['risk_level']
        self.risk_model = RandomForestClassifier(n_estimators=100, random_state=42)
        self.risk_model.fit(X, y_risk)
    
    def predict(self, production_type, location, season, capital, month):
        """Generate comprehensive prediction for chicken farming"""
        # Prepare input for prediction
        input_data = pd.DataFrame([{
            'location_enc': self.location_encoder.transform([location])[0],
            'season_enc': self.season_encoder.transform([season])[0],
            'month': month,
            'production_type_enc': self.production_type_encoder.transform([production_type])[0]
        }])
        
        # Make predictions
        predicted_demand = int(self.demand_model.predict(input_data)[0])
        predicted_demand = max(100, predicted_demand)  # Ensure minimum
        
        risk_level = self.risk_model.predict(input_data)[0]
        risk_probabilities = self.risk_model.predict_proba(input_data)[0]
        risk_score = max(risk_probabilities)
        demand_confidence = self.demand_model.score(
            self.training_data[['location_enc', 'season_enc', 'month', 'production_type_enc']],
            self.training_data['demand']
        )
        
        # Get average price from training data
        price_data = self.training_data[
            (self.training_data['location'] == location) &
            (self.training_data['season'] == season) &
            (self.training_data['production_type'] == production_type)
        ]['avg_price']
        avg_price = price_data.mean() if not price_data.empty else 6.50
        
        # Calculate costs and recommendations
        costs = self._calculate_costs(production_type, predicted_demand, capital)
        
        # Generate material requirements
        material_requirements = self._get_material_requirements(
            production_type, costs['recommended_quantity'], avg_price
        )
        
        # Generate feeding schedule
        feeding_schedule = self._get_feeding_schedule(production_type, costs['recommended_quantity'])
        
        # Generate advice
        advice = self._generate_advice(risk_level, season, location, production_type)
        
        return {
            'predicted_demand': predicted_demand,
            'demand_confidence': round(min(demand_confidence, 0.95), 3),
            'risk_level': risk_level,
            'risk_score': round(risk_score, 3),
            'avg_price': round(avg_price, 2),
            'recommended_quantity': costs['recommended_quantity'],
            'capital_input': capital,
            'cost_per_bird': costs['cost_per_bird'],
            'total_production_cost': costs['total_production_cost'],
            'projected_revenue': costs['projected_revenue'],
            'projected_profit': costs['projected_profit'],
            'roi_percentage': costs['roi_percentage'],
            'material_requirements': material_requirements,
            'feeding_schedule': feeding_schedule,
            'market_recommendation': advice['market_recommendation'],
            'advice': advice['bullet_points']
        }
    
    def _calculate_costs(self, production_type, predicted_demand, capital):
        """Calculate production costs and financial projections"""
        # Cost constants
        BROILER_COSTS = {
            'chick': 2.50,
            'starter_feed_per_bird_kg': 1.5,
            'grower_feed_per_bird_kg': 3.0,
            'finisher_feed_per_bird_kg': 4.0,
            'starter_feed_bag_price': 28.00,
            'grower_feed_bag_price': 25.00,
            'finisher_feed_bag_price': 22.00,
            'vaccine_per_100_birds': 15.00,
            'medication_per_100_birds': 12.00,
            'litter_per_100_birds': 8.00,
            'drinker_per_50_birds': 12.00,
            'feeder_per_50_birds': 10.00,
            'electricity_per_100_birds': 20.00,
            'labor_per_100_birds': 30.00,
            'sale_price': 6.50
        }
        
        LAYER_COSTS = {
            'chick': 4.00,
            'starter_feed_per_bird_kg': 2.0,
            'grower_feed_per_bird_kg': 5.0,
            'layer_feed_per_bird_kg': 45.0,
            'starter_feed_bag_price': 28.00,
            'grower_feed_bag_price': 25.00,
            'layer_feed_bag_price': 26.00,
            'vaccine_per_100_birds': 20.00,
            'medication_per_100_birds': 15.00,
            'litter_per_100_birds': 10.00,
            'drinker_per_50_birds': 12.00,
            'feeder_per_50_birds': 10.00,
            'electricity_per_100_birds': 25.00,
            'labor_per_100_birds': 40.00,
            'sale_price': 8.00
        }
        
        costs = BROILER_COSTS if production_type == 'broiler' else LAYER_COSTS
        
        # Calculate recommended quantity
        max_by_capital = capital // costs['chick'] if capital > 0 else 0
        max_by_demand = int(predicted_demand * 0.4)
        recommended_quantity = max(10, min(max_by_capital, max_by_demand))
        
        # Calculate total costs
        total_chick_cost = recommended_quantity * costs['chick']
        
        # Feed costs
        if production_type == 'broiler':
            total_feed_kg = (
                recommended_quantity * costs['starter_feed_per_bird_kg'] +
                recommended_quantity * costs['grower_feed_per_bird_kg'] +
                recommended_quantity * costs['finisher_feed_per_bird_kg']
            )
            total_feed_bags = total_feed_kg / 50  # 50kg bags
            feed_cost = (
                (recommended_quantity * costs['starter_feed_per_bird_kg'] / 50) * costs['starter_feed_bag_price'] +
                (recommended_quantity * costs['grower_feed_per_bird_kg'] / 50) * costs['grower_feed_bag_price'] +
                (recommended_quantity * costs['finisher_feed_per_bird_kg'] / 50) * costs['finisher_feed_bag_price']
            )
        else:  # layer
            total_feed_kg = (
                recommended_quantity * costs['starter_feed_per_bird_kg'] +
                recommended_quantity * costs['grower_feed_per_bird_kg'] +
                recommended_quantity * costs['layer_feed_per_bird_kg']
            )
            feed_cost = (
                (recommended_quantity * costs['starter_feed_per_bird_kg'] / 50) * costs['starter_feed_bag_price'] +
                (recommended_quantity * costs['grower_feed_per_bird_kg'] / 50) * costs['grower_feed_bag_price'] +
                (recommended_quantity * costs['layer_feed_per_bird_kg'] / 50) * costs['layer_feed_bag_price']
            )
        
        # Other costs
        other_costs = (
            (recommended_quantity / 100) * costs['vaccine_per_100_birds'] +
            (recommended_quantity / 100) * costs['medication_per_100_birds'] +
            (recommended_quantity / 100) * costs['litter_per_100_birds'] +
            (recommended_quantity / 50) * costs['drinker_per_50_birds'] +
            (recommended_quantity / 50) * costs['feeder_per_50_birds'] +
            (recommended_quantity / 100) * costs['electricity_per_100_birds'] +
            (recommended_quantity / 100) * costs['labor_per_100_birds']
        )
        
        total_production_cost = total_chick_cost + feed_cost + other_costs
        cost_per_bird = total_production_cost / recommended_quantity if recommended_quantity > 0 else 0
        
        # Financial projections
        projected_revenue = recommended_quantity * costs['sale_price']
        projected_profit = projected_revenue - total_production_cost
        roi_percentage = (projected_profit / total_production_cost * 100) if total_production_cost > 0 else 0
        
        return {
            'recommended_quantity': recommended_quantity,
            'cost_per_bird': round(cost_per_bird, 2),
            'total_production_cost': round(total_production_cost, 2),
            'projected_revenue': round(projected_revenue, 2),
            'projected_profit': round(projected_profit, 2),
            'roi_percentage': round(roi_percentage, 1)
        }
    
    def _get_material_requirements(self, production_type, quantity, avg_price):
        """Generate detailed material requirements list"""
        costs = self.BROILER_COSTS if production_type == 'broiler' else self.LAYER_COSTS
        
        requirements = []
        
        # Day old chicks
        requirements.append({
            'item': 'Day Old Chicks',
            'quantity': quantity,
            'unit': 'birds',
            'unit_cost': costs['chick'],
            'total_cost': quantity * costs['chick']
        })
        
        # Feed requirements
        if production_type == 'broiler':
            starter_bags = (quantity * costs['starter_feed_per_bird_kg']) / 50
            grower_bags = (quantity * costs['grower_feed_per_bird_kg']) / 50
            finisher_bags = (quantity * costs['finisher_feed_per_bird_kg']) / 50
            
            requirements.extend([
                {
                    'item': 'Starter Feed (0-2 weeks)',
                    'quantity': round(starter_bags, 1),
                    'unit': '50kg bags',
                    'unit_cost': costs['starter_feed_bag_price'],
                    'total_cost': round(starter_bags * costs['starter_feed_bag_price'], 2)
                },
                {
                    'item': 'Grower Feed (3-5 weeks)',
                    'quantity': round(grower_bags, 1),
                    'unit': '50kg bags',
                    'unit_cost': costs['grower_feed_bag_price'],
                    'total_cost': round(grower_bags * costs['grower_feed_bag_price'], 2)
                },
                {
                    'item': 'Finisher Feed (6-7 weeks)',
                    'quantity': round(finisher_bags, 1),
                    'unit': '50kg bags',
                    'unit_cost': costs['finisher_feed_bag_price'],
                    'total_cost': round(finisher_bags * costs['finisher_feed_bag_price'], 2)
                }
            ])
        else:  # layer
            starter_bags = (quantity * costs['starter_feed_per_bird_kg']) / 50
            grower_bags = (quantity * costs['grower_feed_per_bird_kg']) / 50
            layer_bags = (quantity * costs['layer_feed_per_bird_kg']) / 50
            
            requirements.extend([
                {
                    'item': 'Starter Feed (0-6 weeks)',
                    'quantity': round(starter_bags, 1),
                    'unit': '50kg bags',
                    'unit_cost': costs['starter_feed_bag_price'],
                    'total_cost': round(starter_bags * costs['starter_feed_bag_price'], 2)
                },
                {
                    'item': 'Grower Feed (7-16 weeks)',
                    'quantity': round(grower_bags, 1),
                    'unit': '50kg bags',
                    'unit_cost': costs['grower_feed_bag_price'],
                    'total_cost': round(grower_bags * costs['grower_feed_bag_price'], 2)
                },
                {
                    'item': 'Layer Feed (17+ weeks)',
                    'quantity': round(layer_bags, 1),
                    'unit': '50kg bags',
                    'unit_cost': costs['layer_feed_bag_price'],
                    'total_cost': round(layer_bags * costs['layer_feed_bag_price'], 2)
                }
            ])
        
        # Equipment and supplies
        requirements.extend([
            {
                'item': 'Vaccines',
                'quantity': round(quantity / 100, 1),
                'unit': 'doses (per 100 birds)',
                'unit_cost': costs['vaccine_per_100_birds'],
                'total_cost': round((quantity / 100) * costs['vaccine_per_100_birds'], 2)
            },
            {
                'item': 'Medication',
                'quantity': round(quantity / 100, 1),
                'unit': 'courses (per 100 birds)',
                'unit_cost': costs['medication_per_100_birds'],
                'total_cost': round((quantity / 100) * costs['medication_per_100_birds'], 2)
            },
            {
                'item': 'Litter Material',
                'quantity': round(quantity / 100, 1),
                'unit': 'bags (per 100 birds)',
                'unit_cost': costs['litter_per_100_birds'],
                'total_cost': round((quantity / 100) * costs['litter_per_100_birds'], 2)
            },
            {
                'item': 'Drinkers',
                'quantity': round(quantity / 50, 1),
                'unit': 'units (per 50 birds)',
                'unit_cost': costs['drinker_per_50_birds'],
                'total_cost': round((quantity / 50) * costs['drinker_per_50_birds'], 2)
            },
            {
                'item': 'Feeders',
                'quantity': round(quantity / 50, 1),
                'unit': 'units (per 50 birds)',
                'unit_cost': costs['feeder_per_50_birds'],
                'total_cost': round((quantity / 50) * costs['feeder_per_50_birds'], 2)
            },
            {
                'item': 'Electricity',
                'quantity': round(quantity / 100, 1),
                'unit': 'estimate (per 100 birds)',
                'unit_cost': costs['electricity_per_100_birds'],
                'total_cost': round((quantity / 100) * costs['electricity_per_100_birds'], 2)
            },
            {
                'item': 'Labor',
                'quantity': round(quantity / 100, 1),
                'unit': 'estimate (per 100 birds)',
                'unit_cost': costs['labor_per_100_birds'],
                'total_cost': round((quantity / 100) * costs['labor_per_100_birds'], 2)
            }
        ])
        
        # Total
        total_cost = sum(item['total_cost'] for item in requirements)
        requirements.append({
            'item': 'TOTAL',
            'quantity': '',
            'unit': '',
            'unit_cost': '',
            'total_cost': round(total_cost, 2)
        })
        
        return requirements
    
    def _get_feeding_schedule(self, production_type, quantity):
        """Generate feeding schedule for the production cycle"""
        if production_type == 'broiler':
            # 7-week broiler cycle
            schedule = [
                {
                    'week': 1,
                    'age_days': '1-7',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 13,
                    'water_per_bird_ml': 50,
                    'total_feed_kg': round(quantity * 13 * 7 / 1000, 1),
                    'notes': 'Keep temperature 32°C, provide 24-hour lighting'
                },
                {
                    'week': 2,
                    'age_days': '8-14',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 25,
                    'water_per_bird_ml': 70,
                    'total_feed_kg': round(quantity * 25 * 7 / 1000, 1),
                    'notes': 'Reduce temperature to 29°C, 20 hours lighting'
                },
                {
                    'week': 3,
                    'age_days': '15-21',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 45,
                    'water_per_bird_ml': 90,
                    'total_feed_kg': round(quantity * 45 * 7 / 1000, 1),
                    'notes': 'Temperature 26°C, 16 hours lighting'
                },
                {
                    'week': 4,
                    'age_days': '22-28',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 65,
                    'water_per_bird_ml': 110,
                    'total_feed_kg': round(quantity * 65 * 7 / 1000, 1),
                    'notes': 'Temperature 24°C, natural lighting'
                },
                {
                    'week': 5,
                    'age_days': '29-35',
                    'feed_type': 'Finisher',
                    'feed_per_bird_g': 85,
                    'water_per_bird_ml': 130,
                    'total_feed_kg': round(quantity * 85 * 7 / 1000, 1),
                    'notes': 'Temperature 22°C, monitor for market weight'
                },
                {
                    'week': 6,
                    'age_days': '36-42',
                    'feed_type': 'Finisher',
                    'feed_per_bird_g': 105,
                    'water_per_bird_ml': 150,
                    'total_feed_kg': round(quantity * 105 * 7 / 1000, 1),
                    'notes': 'Prepare for market, final weight check'
                },
                {
                    'week': 7,
                    'age_days': '43-49',
                    'feed_type': 'Finisher',
                    'feed_per_bird_g': 120,
                    'water_per_bird_ml': 170,
                    'total_feed_kg': round(quantity * 120 * 7 / 1000, 1),
                    'notes': 'Market ready, arrange buyers'
                }
            ]
        else:  # layer
            # 20+ week layer cycle (showing first 20 weeks)
            schedule = [
                {
                    'week': 1,
                    'age_days': '1-7',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 10,
                    'water_per_bird_ml': 30,
                    'total_feed_kg': round(quantity * 10 * 7 / 1000, 1),
                    'notes': 'Temperature 32°C, 24-hour lighting'
                },
                {
                    'week': 2,
                    'age_days': '8-14',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 18,
                    'water_per_bird_ml': 45,
                    'total_feed_kg': round(quantity * 18 * 7 / 1000, 1),
                    'notes': 'Temperature 30°C, 20 hours lighting'
                },
                {
                    'week': 3,
                    'age_days': '15-21',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 25,
                    'water_per_bird_ml': 60,
                    'total_feed_kg': round(quantity * 25 * 7 / 1000, 1),
                    'notes': 'Temperature 28°C, 16 hours lighting'
                },
                {
                    'week': 4,
                    'age_days': '22-28',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 32,
                    'water_per_bird_ml': 75,
                    'total_feed_kg': round(quantity * 32 * 7 / 1000, 1),
                    'notes': 'Temperature 26°C, 12 hours lighting'
                },
                {
                    'week': 5,
                    'age_days': '29-35',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 38,
                    'water_per_bird_ml': 85,
                    'total_feed_kg': round(quantity * 38 * 7 / 1000, 1),
                    'notes': 'Temperature 24°C, 10 hours lighting'
                },
                {
                    'week': 6,
                    'age_days': '36-42',
                    'feed_type': 'Starter',
                    'feed_per_bird_g': 42,
                    'water_per_bird_ml': 95,
                    'total_feed_kg': round(quantity * 42 * 7 / 1000, 1),
                    'notes': 'Temperature 22°C, 8 hours lighting'
                },
                {
                    'week': 7,
                    'age_days': '43-49',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 48,
                    'water_per_bird_ml': 105,
                    'total_feed_kg': round(quantity * 48 * 7 / 1000, 1),
                    'notes': 'Transition to grower feed'
                },
                {
                    'week': 8,
                    'age_days': '50-56',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 55,
                    'water_per_bird_ml': 115,
                    'total_feed_kg': round(quantity * 55 * 7 / 1000, 1),
                    'notes': 'Monitor growth rate'
                },
                {
                    'week': 9,
                    'age_days': '57-63',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 62,
                    'water_per_bird_ml': 125,
                    'total_feed_kg': round(quantity * 62 * 7 / 1000, 1),
                    'notes': 'Continue grower phase'
                },
                {
                    'week': 10,
                    'age_days': '64-70',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 68,
                    'water_per_bird_ml': 135,
                    'total_feed_kg': round(quantity * 68 * 7 / 1000, 1),
                    'notes': 'Prepare for layer feed transition'
                },
                {
                    'week': 11,
                    'age_days': '71-77',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 75,
                    'water_per_bird_ml': 145,
                    'total_feed_kg': round(quantity * 75 * 7 / 1000, 1),
                    'notes': 'Final grower week'
                },
                {
                    'week': 12,
                    'age_days': '78-84',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 82,
                    'water_per_bird_ml': 155,
                    'total_feed_kg': round(quantity * 82 * 7 / 1000, 1),
                    'notes': 'Monitor for first eggs'
                },
                {
                    'week': 13,
                    'age_days': '85-91',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 88,
                    'water_per_bird_ml': 165,
                    'total_feed_kg': round(quantity * 88 * 7 / 1000, 1),
                    'notes': 'Onset of lay expected'
                },
                {
                    'week': 14,
                    'age_days': '92-98',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 95,
                    'water_per_bird_ml': 175,
                    'total_feed_kg': round(quantity * 95 * 7 / 1000, 1),
                    'notes': 'Peak production approaching'
                },
                {
                    'week': 15,
                    'age_days': '99-105',
                    'feed_type': 'Grower',
                    'feed_per_bird_g': 102,
                    'water_per_bird_ml': 185,
                    'total_feed_kg': round(quantity * 102 * 7 / 1000, 1),
                    'notes': 'Transition to layer feed'
                },
                {
                    'week': 16,
                    'age_days': '106-112',
                    'feed_type': 'Layer',
                    'feed_per_bird_g': 110,
                    'water_per_bird_ml': 195,
                    'total_feed_kg': round(quantity * 110 * 7 / 1000, 1),
                    'notes': 'Layer phase begins'
                },
                {
                    'week': 17,
                    'age_days': '113-119',
                    'feed_type': 'Layer',
                    'feed_per_bird_g': 115,
                    'water_per_bird_ml': 200,
                    'total_feed_kg': round(quantity * 115 * 7 / 1000, 1),
                    'notes': 'Peak production phase'
                },
                {
                    'week': 18,
                    'age_days': '120-126',
                    'feed_type': 'Layer',
                    'feed_per_bird_g': 120,
                    'water_per_bird_ml': 205,
                    'total_feed_kg': round(quantity * 120 * 7 / 1000, 1),
                    'notes': 'Maintain peak production'
                },
                {
                    'week': 19,
                    'age_days': '127-133',
                    'feed_type': 'Layer',
                    'feed_per_bird_g': 120,
                    'water_per_bird_ml': 210,
                    'total_feed_kg': round(quantity * 120 * 7 / 1000, 1),
                    'notes': 'Stable production'
                },
                {
                    'week': 20,
                    'age_days': '134-140',
                    'feed_type': 'Layer',
                    'feed_per_bird_g': 120,
                    'water_per_bird_ml': 215,
                    'total_feed_kg': round(quantity * 120 * 7 / 1000, 1),
                    'notes': 'Full production cycle'
                }
            ]
        
        return schedule
    
    def _generate_advice(self, risk_level, season, location, production_type):
        """Generate contextual advice based on risk and conditions"""
        advice_map = {
            ('low', 'summer', 'Harare', 'broiler'): {
                'market_recommendation': 'High demand period. Consider maximum production within your capital.',
                'bullet_points': [
                    'Harare market offers best prices for broilers in summer season.',
                    'Secure feed supply contracts early as demand for inputs also rises.',
                    'Consider expanding production capacity for next cycle.'
                ]
            },
            ('low', 'summer', 'Harare', 'layer'): {
                'market_recommendation': 'Good egg demand in urban areas. Optimize for quality.',
                'bullet_points': [
                    'Harare consumers prefer premium quality eggs with good shell quality.',
                    'Invest in proper housing to reduce stress and maintain production.',
                    'Consider direct-to-consumer sales for better margins.'
                ]
            },
            ('medium', 'summer', 'Seke', 'broiler'): {
                'market_recommendation': 'Moderate market conditions. Produce conservatively at 70% of recommended.',
                'bullet_points': [
                    'Seke market is growing but still developing. Build relationships with local buyers.',
                    'Focus on consistent quality to establish reputation.',
                    'Consider mixed marketing to both local and Harare markets.'
                ]
            },
            ('high', 'winter', 'Murehwa', 'layer'): {
                'market_recommendation': 'Low demand period. Consider delaying production or targeting niche markets.',
                'bullet_points': [
                    'Rural markets have limited purchasing power in winter months.',
                    'Consider value-added products like processed chicken to increase margins.',
                    'Focus on reducing costs through efficient feed management.'
                ]
            }
        }
        
        # Default advice if specific combination not found
        default_advice = {
            'low': {
                'market_recommendation': 'Favorable market conditions. Proceed with recommended production.',
                'bullet_points': [
                    'Market conditions support your production plans.',
                    'Focus on quality to maximize returns.',
                    'Monitor feed costs and optimize feeding schedule.'
                ]
            },
            'medium': {
                'market_recommendation': 'Moderate conditions. Consider conservative production.',
                'bullet_points': [
                    'Market shows moderate demand. Produce at 70-80% of recommended.',
                    'Diversify marketing channels to reduce risk.',
                    'Maintain flexibility to adjust production as needed.'
                ]
            },
            'high': {
                'market_recommendation': 'Challenging conditions. Consider delaying or reducing production.',
                'bullet_points': [
                    'Low demand period. Consider alternative markets or products.',
                    'Focus on cost reduction and efficiency improvements.',
                    'Build relationships with buyers for future opportunities.'
                ]
            }
        }
        
        key = (risk_level, season, location, production_type)
        return advice_map.get(key, default_advice[risk_level])

# Cost constants as class attributes
PredictionEngine.BROILER_COSTS = {
    'chick': 2.50,
    'starter_feed_per_bird_kg': 1.5,
    'grower_feed_per_bird_kg': 3.0,
    'finisher_feed_per_bird_kg': 4.0,
    'starter_feed_bag_price': 28.00,
    'grower_feed_bag_price': 25.00,
    'finisher_feed_bag_price': 22.00,
    'vaccine_per_100_birds': 15.00,
    'medication_per_100_birds': 12.00,
    'litter_per_100_birds': 8.00,
    'drinker_per_50_birds': 12.00,
    'feeder_per_50_birds': 10.00,
    'electricity_per_100_birds': 20.00,
    'labor_per_100_birds': 30.00,
    'sale_price': 6.50
}

PredictionEngine.LAYER_COSTS = {
    'chick': 4.00,
    'starter_feed_per_bird_kg': 2.0,
    'grower_feed_per_bird_kg': 5.0,
    'layer_feed_per_bird_kg': 45.0,
    'starter_feed_bag_price': 28.00,
    'grower_feed_bag_price': 25.00,
    'layer_feed_bag_price': 26.00,
    'vaccine_per_100_birds': 20.00,
    'medication_per_100_birds': 15.00,
    'litter_per_100_birds': 10.00,
    'drinker_per_50_birds': 12.00,
    'feeder_per_50_birds': 10.00,
    'electricity_per_100_birds': 25.00,
    'labor_per_100_birds': 40.00,
    'sale_price': 8.00
}

# Instantiate at module level
engine = PredictionEngine()
