import requests
import json
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import math

class EnhancedPredictionEngine:
    def __init__(self):
        self.weather_api_key = None  # Will need to be configured
        self.base_url = "http://api.openweathermap.org/data/2.5"
        self.demand_model = None
        self.risk_model = None
        self.location_encoder = LabelEncoder()
        self.season_encoder = LabelEncoder()
        self.production_type_encoder = LabelEncoder()
        self.training_data = None
        
        # Zimbabwe location coordinates
        self.zimbabwe_locations = {
            'Harare': {'lat': -17.8252, 'lon': 31.0335},
            'Seke': {'lat': -18.0167, 'lon': 30.9167},
            'Murehwa': {'lat': -17.6500, 'lon': 32.1333},
            'Mutare': {'lat': -18.9700, 'lon': 32.6667},
            'Gweru': {'lat': -19.4500, 'lon': 29.8167},
            'Masvingo': {'lat': -20.0637, 'lon': 30.8270}
        }
        
        # Initialize models
        self._generate_training_data()
        self._train_models()
    
    def get_weather_data(self, location):
        """Get current and forecast weather data for Zimbabwe location"""
        if location not in self.zimbabwe_locations:
            return self._get_simulated_weather(location)
        
        coords = self.zimbabwe_locations[location]
        
        # Simulate weather data since we don't have API key
        # In production, this would call real weather API
        return self._get_simulated_weather(location)
    
    def _get_simulated_weather(self, location):
        """Simulate realistic weather data for Zimbabwe locations"""
        current_date = datetime.now()
        month = current_date.month
        
        # Base weather patterns by month for Zimbabwe
        weather_patterns = {
            1: {'temp': 22, 'humidity': 65, 'condition': 'partly_cloudy'},  # January - Summer
            2: {'temp': 21, 'humidity': 70, 'condition': 'rainy'},          # February
            3: {'temp': 20, 'humidity': 60, 'condition': 'partly_cloudy'},  # March
            4: {'temp': 19, 'humidity': 55, 'condition': 'sunny'},        # April - Autumn
            5: {'temp': 17, 'humidity': 50, 'condition': 'sunny'},         # May
            6: {'temp': 15, 'humidity': 45, 'condition': 'sunny'},         # June - Winter
            7: {'temp': 15, 'humidity': 40, 'condition': 'sunny'},         # July
            8: {'temp': 18, 'humidity': 45, 'condition': 'partly_cloudy'}, # August
            9: {'temp': 21, 'humidity': 50, 'condition': 'partly_cloudy'}, # September - Spring
            10: {'temp': 23, 'humidity': 55, 'condition': 'sunny'},        # October
            11: {'temp': 22, 'humidity': 60, 'condition': 'partly_cloudy'}, # November
            12: {'temp': 21, 'humidity': 65, 'condition': 'rainy'}         # December
        }
        
        base_weather = weather_patterns.get(month, weather_patterns[1])
        
        # Add some variation based on location
        location_adjustments = {
            'Harare': {'temp_adj': 0, 'humidity_adj': 0},
            'Seke': {'temp_adj': -1, 'humidity_adj': 5},
            'Murehwa': {'temp_adj': -2, 'humidity_adj': 10},
            'Mutare': {'temp_adj': -3, 'humidity_adj': 15},
            'Gweru': {'temp_adj': -2, 'humidity_adj': -5},
            'Masvingo': {'temp_adj': -1, 'humidity_adj': 5}
        }
        
        adj = location_adjustments.get(location, {'temp_adj': 0, 'humidity_adj': 0})
        
        # Generate 7-day forecast
        forecast = []
        for i in range(7):
            date = current_date + timedelta(days=i)
            temp_variation = np.random.normal(0, 2)
            humidity_variation = np.random.normal(0, 5)
            
            forecast.append({
                'date': date.strftime('%Y-%m-%d'),
                'temperature': round(base_weather['temp'] + adj['temp_adj'] + temp_variation, 1),
                'humidity': max(20, min(95, base_weather['humidity'] + adj['humidity_adj'] + humidity_variation)),
                'condition': base_weather['condition'],
                'wind_speed': round(np.random.uniform(5, 15), 1),
                'rainfall': round(np.random.uniform(0, 10) if 'rainy' in base_weather['condition'] else 0, 1)
            })
        
        return {
            'current': forecast[0],
            'forecast': forecast,
            'summary': self._generate_weather_summary(forecast)
        }
    
    def _generate_weather_summary(self, forecast):
        """Generate weather summary for chicken farming recommendations"""
        avg_temp = sum(day['temperature'] for day in forecast) / len(forecast)
        avg_humidity = sum(day['humidity'] for day in forecast) / len(forecast)
        rainy_days = sum(1 for day in forecast if day['rainfall'] > 2)
        
        if avg_temp > 25:
            temp_stress = "High temperature stress expected"
        elif avg_temp < 15:
            temp_stress = "Low temperature stress expected"
        else:
            temp_stress = "Optimal temperature range"
        
        if avg_humidity > 70:
            humidity_stress = "High humidity - increased disease risk"
        elif avg_humidity < 40:
            humidity_stress = "Low humidity - dehydration risk"
        else:
            humidity_stress = "Optimal humidity levels"
        
        return {
            'temperature_stress': temp_stress,
            'humidity_stress': humidity_stress,
            'rainy_days': rainy_days,
            'overall_conditions': f"Average temp: {avg_temp:.1f}°C, Humidity: {avg_humidity:.0f}%"
        }
    
    def get_market_trends(self, location, production_type):
        """Get real-time market trends and demand predictions"""
        current_date = datetime.now()
        month = current_date.month
        
        # Simulate real-time market data
        # In production, this would integrate with actual market data sources
        
        # Base demand patterns with seasonal variations
        seasonal_multipliers = {
            'broiler': {
                1: 1.2, 2: 1.1, 3: 1.0, 4: 0.9, 5: 0.8, 6: 0.7,
                7: 0.8, 8: 0.9, 9: 1.0, 10: 1.1, 11: 1.2, 12: 1.3
            },
            'layer': {
                1: 1.0, 2: 1.0, 3: 1.1, 4: 1.2, 5: 1.3, 6: 1.2,
                7: 1.1, 8: 1.0, 9: 1.0, 10: 1.1, 11: 1.1, 12: 1.0
            }
        }
        
        # Location demand factors
        location_factors = {
            'Harare': {'broiler': 1.0, 'layer': 1.0},
            'Seke': {'broiler': 0.3, 'layer': 0.3},
            'Murehwa': {'broiler': 0.2, 'layer': 0.2},
            'Mutare': {'broiler': 0.4, 'layer': 0.3},
            'Gweru': {'broiler': 0.3, 'layer': 0.3},
            'Masvingo': {'broiler': 0.3, 'layer': 0.3}
        }
        
        base_demand = 5000 if production_type == 'broiler' else 2000
        seasonal_mult = seasonal_multipliers[production_type][month]
        location_mult = location_factors.get(location, {'broiler': 0.5, 'layer': 0.5})[production_type]
        
        # Add some market volatility
        volatility = np.random.normal(1.0, 0.1)
        predicted_demand = int(base_demand * seasonal_mult * location_mult * volatility)
        
        # Price trends
        base_price = 6.5 if production_type == 'broiler' else 8.0
        price_trend = np.random.choice(['increasing', 'stable', 'decreasing'], 
                                     p=[0.4, 0.3, 0.3])
        
        if price_trend == 'increasing':
            price_multiplier = 1.1
            price_outlook = "Prices expected to rise due to increased demand"
        elif price_trend == 'decreasing':
            price_multiplier = 0.95
            price_outlook = "Prices expected to stabilize due to market competition"
        else:
            price_multiplier = 1.0
            price_outlook = "Prices expected to remain stable"
        
        current_price = round(base_price * price_multiplier, 2)
        
        # Competition analysis
        competition_level = self._assess_competition(location, production_type)
        
        return {
            'predicted_demand': predicted_demand,
            'current_price': current_price,
            'price_trend': price_trend,
            'price_outlook': price_outlook,
            'competition_level': competition_level,
            'market_sentiment': self._get_market_sentiment(production_type, month),
            'recommendation': self._generate_market_recommendation(
                predicted_demand, price_trend, competition_level, location
            )
        }
    
    def _assess_competition(self, location, production_type):
        """Assess competition level in the market"""
        # Simulate competition data based on location and production type
        location_scores = {
            'Harare': {'broiler': 'high', 'layer': 'high'},
            'Seke': {'broiler': 'medium', 'layer': 'medium'},
            'Murehwa': {'broiler': 'low', 'layer': 'low'},
            'Mutare': {'broiler': 'medium', 'layer': 'medium'},
            'Gweru': {'broiler': 'medium', 'layer': 'medium'},
            'Masvingo': {'broiler': 'medium', 'layer': 'medium'}
        }
        
        return location_scores.get(location, {'broiler': 'medium', 'layer': 'medium'})[production_type]
    
    def _get_market_sentiment(self, production_type, month):
        """Get current market sentiment"""
        if production_type == 'broiler':
            if month in [11, 12, 1]:  # Holiday season
                return "Strong demand during festive season"
            elif month in [6, 7, 8]:  # Winter
                return "Moderate demand, prices stable"
            else:
                return "Normal market conditions"
        else:  # layer
            if month in [3, 4, 5]:  # Pre-winter
                return "Increasing demand for eggs"
            else:
                return "Stable egg market"
    
    def _generate_market_recommendation(self, demand, price_trend, competition, location):
        """Generate market-specific recommendations"""
        if demand > 4000 and price_trend == 'increasing':
            return "Excellent market conditions - maximize production"
        elif demand > 2000 and price_trend == 'stable':
            return "Good market conditions - proceed with planned production"
        elif demand < 2000 or price_trend == 'decreasing':
            return "Challenging market - consider reducing production or finding niche markets"
        elif competition == 'high':
            return "Competitive market - focus on quality and differentiation"
        else:
            return "Favorable conditions for production"
    
    def get_chicken_management_recommendations(self, weather_data, production_type):
        """Generate chicken management recommendations based on weather"""
        current = weather_data['current']
        summary = weather_data['summary']
        recommendations = []
        
        # Temperature-based recommendations
        if current['temperature'] > 28:
            recommendations.extend([
                "Install additional cooling systems and fans",
                "Increase water availability to prevent dehydration",
                "Provide shade and reduce stocking density",
                "Monitor for heat stress symptoms"
            ])
        elif current['temperature'] < 15:
            recommendations.extend([
                "Increase house temperature with heaters or heat lamps",
                "Provide additional bedding for insulation",
                "Reduce ventilation to conserve heat",
                "Monitor for respiratory issues"
            ])
        else:
            recommendations.append("Temperature is optimal for chicken production")
        
        # Humidity-based recommendations
        if current['humidity'] > 70:
            recommendations.extend([
                "Increase ventilation to reduce moisture",
                "Monitor for fungal infections and respiratory diseases",
                "Keep litter dry and change frequently",
                "Consider using dehumidifiers if available"
            ])
        elif current['humidity'] < 40:
            recommendations.extend([
                "Increase humidity through water sprinklers",
                "Monitor for respiratory issues due to dry air",
                "Ensure adequate water consumption"
            ])
        
        # Rain-based recommendations
        if current['rainfall'] > 5:
            recommendations.extend([
                "Ensure proper drainage around chicken houses",
                "Protect feed from moisture contamination",
                "Check for leaks in housing structures",
                "Monitor for increased disease risk in wet conditions"
            ])
        
        # Production-specific recommendations
        if production_type == 'broiler':
            recommendations.append("Focus on rapid growth management with optimal feed conversion")
            if current['temperature'] > 25:
                recommendations.append("Consider adjusting feed formulation for heat stress")
        else:  # layer
            recommendations.append("Monitor egg production and quality closely")
            recommendations.append("Ensure optimal lighting conditions for consistent laying")
        
        # Add weather summary
        recommendations.insert(0, f"Weather Conditions: {summary['overall_conditions']}")
        recommendations.insert(1, f"Temperature Stress: {summary['temperature_stress']}")
        recommendations.insert(2, f"Humidity Stress: {summary['humidity_stress']}")
        
        return recommendations
    
    def generate_comprehensive_prediction(self, production_type, location, season, capital, month):
        """Generate comprehensive prediction with real-time data"""
        # Get weather data
        weather_data = self.get_weather_data(location)
        
        # Get market trends
        market_data = self.get_market_trends(location, production_type)
        
        # Get management recommendations
        management_recommendations = self.get_chicken_management_recommendations(
            weather_data, production_type
        )
        
        # Generate traditional prediction
        traditional_prediction = self._generate_traditional_prediction(
            production_type, location, season, capital, month
        )
        
        # Enhance with real-time data
        enhanced_prediction = {
            **traditional_prediction,
            'production_type': production_type,
            'location': location,
            'season': season,
            'capital_input': capital,
            'month': month,
            'weather_data': weather_data,
            'market_trends': market_data,
            'management_recommendations': management_recommendations,
            'real_time_insights': self._generate_real_time_insights(
                weather_data, market_data, production_type
            )
        }
        
        return enhanced_prediction
    
    def _generate_traditional_prediction(self, production_type, location, season, capital, month):
        """Generate traditional prediction using existing ML models"""
        # This would use the existing prediction logic
        # For now, return basic structure
        return {
            'predicted_demand': 3000,
            'risk_level': 'medium',
            'recommended_quantity': 100,
            'projected_profit': 500,
            'demand_confidence': 0.85,
            'total_production_cost': 2000,
            'projected_revenue': 2500,
            'material_requirements': [],
            'feeding_schedule': []
        }
    
    def _generate_real_time_insights(self, weather_data, market_data, production_type):
        """Generate insights based on real-time data"""
        insights = []
        
        # Weather-based insights
        if weather_data['summary']['rainy_days'] > 3:
            insights.append("High rainfall expected - increase disease prevention measures")
        
        if weather_data['current']['temperature'] > 30:
            insights.append("Extreme heat warning - implement emergency cooling measures")
        
        # Market-based insights
        if market_data['price_trend'] == 'increasing':
            insights.append("Rising prices suggest good profit potential")
        elif market_data['competition_level'] == 'high':
            insights.append("High competition - focus on product quality and marketing")
        
        # Production-specific insights
        if production_type == 'broiler' and market_data['predicted_demand'] > 4000:
            insights.append("Strong broiler demand - consider expanding production")
        elif production_type == 'layer' and market_data['price_trend'] == 'stable':
            insights.append("Stable egg market - good for long-term planning")
        
        return insights
    
    def _generate_training_data(self):
        """Generate training data for ML models"""
        # This would contain the existing training data logic
        pass
    
    def _train_models(self):
        """Train ML models"""
        # This would contain the existing model training logic
        pass
